import os

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, User, Jobcard 
from datetime import datetime 

import os
from flask import Flask

app = Flask(__name__)
# Fallback security key if not set in the environment variables
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-security-key-12345') 

# Production: Connects to the free Render PostgreSQL database database
# Local: Automatically drops back to your testing jobcard.db
DATABASE_URL = os.environ.get('DATABASE_URL')
if DATABASE_URL:
    # Modern SQLAlchemy requires 'postgresql://' instead of 'postgres://'
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///jobcard.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Authentication Routes ---

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        
        flash('Invalid username or password')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- Core Jobcard System Routes ---

@app.route('/dashboard')
@login_required
def dashboard():
    # Capture the filtering choice from the URL parameters (?filter=...)
    status_filter = request.args.get('filter')
    
    # 1. Base counts (always accurate regardless of what view filter is active)
    active_count = Jobcard.query.filter_by(technician_id=current_user.id, status='Active').count()
    completed_count = Jobcard.query.filter_by(technician_id=current_user.id, status='Completed').count()
    
    # 2. Filtered Job Queue Query Pipeline
    query = Jobcard.query.filter_by(technician_id=current_user.id)
    
    if status_filter == 'active':
        jobs = query.filter_by(status='Active').all()
    elif status_filter == 'completed':
        jobs = query.filter_by(status='Completed').all()
    else:
        # Default view shows everything in the database
        jobs = query.all()
        
    return render_template('dashboard.html', 
                           jobs=jobs, 
                           active_count=active_count, 
                           completed_count=completed_count,
                           current_filter=status_filter)

@app.route('/new_job', methods=['GET', 'POST'])
@login_required
def new_job():
    if request.method == 'POST':
        site = request.form.get('site_name')
        addr = request.form.get('address')
        desc = request.form.get('description')
        
        # Link to current_user.id automatically for security tracking
        new_j = Jobcard(site_name=site, address=addr, description=desc, technician_id=current_user.id)
        db.session.add(new_j)
        db.session.commit()
        
        flash('Job Card successfully logged!')
        return redirect(url_for('dashboard'))
        
    return render_template('new_job.html')

@app.route('/edit_job/<int:job_id>', methods=['GET', 'POST'])
@login_required
def edit_job(job_id):
    # Fetch the job card or throw a 404 if it doesn't exist
    job = Jobcard.query.get_or_404(job_id)
    
    # Security check: Ensure this technician owns this job card
    if job.technician_id != current_user.id:
        flash("You do not have permission to modify this job card.")
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        old_status = job.status
        new_status = request.form.get('status')

        # Update text details safely
        job.site_name = request.form.get('site_name')
        job.address = request.form.get('address')
        job.description = request.form.get('description')

        # Time Session Tracking Logic during status switch
        if old_status == 'Active' and new_status == 'Completed':
            # Job is changing from Active to Completed: close out the active tracking session
            if job.time_in:
                session_duration = datetime.utcnow() - job.time_in
                job.accumulated_seconds += int(session_duration.total_seconds())
            job.time_out = datetime.utcnow()
            job.status = 'Completed'
            
        elif old_status == 'Completed' and new_status == 'Active':
            # Job is being re-opened from Completed back to Active: start a fresh tracking clock
            job.time_in = datetime.utcnow()
            job.time_out = None
            job.status = 'Active'
        else:
            # Status didn't transition out of its current state, keep it as is
            job.status = new_status

        try:
            db.session.commit()
            flash(f"Job Card #{job.id} updated successfully!")
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.session.rollback()
            flash("An error occurred while saving changes to the database.")
            print(f"Database commit error: {e}")

    return render_template('edit_job.html', job=job)

@app.route('/toggle_status/<int:job_id>')
@login_required
def toggle_status(job_id):
    job = Jobcard.query.get_or_404(job_id)
    
    if job.technician_id != current_user.id:
        flash("Unauthorized action.")
        return redirect(url_for('dashboard'))
        
    if job.status == 'Active':
        # Closing the session: lock time_out and save the session duration
        job.status = 'Completed'
        job.time_out = datetime.utcnow()
        
        if job.time_in:
            session_duration = job.time_out - job.time_in
            job.accumulated_seconds += int(session_duration.total_seconds())
            
        flash(f"Job paused/completed! Total Time Spent: {job.time_spent}")
    else:
        # Re-opening the job: start a brand new session from right now
        job.status = 'Active'
        job.time_in = datetime.utcnow() # Reset session start time to now
        job.time_out = None             # Clear the old finish marker
        flash("Job re-opened! Tracking resumed.")
        
    db.session.commit()
    return redirect(url_for('dashboard'))


# --- Initialization Block ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all()  # Build database structural maps
        
        # Auto-verify or create our login access gateway profile
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            new_admin = User(username='admin')
            new_admin.set_password('password123')
            db.session.add(new_admin)
            db.session.commit()
            print("--- Automatic admin account generated! ---")
            
    app.run(debug=True)