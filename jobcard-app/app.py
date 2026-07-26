import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_migrate import Migrate

from models import db, User, Jobcard, Material
from config import ProductionConfig

app = Flask(__name__)
app.config.from_object(ProductionConfig)

DATABASE_URL = os.environ.get('DATABASE_URL')
if DATABASE_URL:
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///jobcard.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
migrate = Migrate(app, db)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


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
        flash('Invalid username or password', 'error')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    status_filter = request.args.get('filter')
    active_count = Jobcard.query.filter_by(technician_id=current_user.id, status='Active').count()
    completed_count = Jobcard.query.filter_by(technician_id=current_user.id, status='Completed').count()

    query = Jobcard.query.filter_by(technician_id=current_user.id)
    if status_filter == 'active':
        jobs = query.filter_by(status='Active').all()
    elif status_filter == 'completed':
        jobs = query.filter_by(status='Completed').all()
    else:
        jobs = query.order_by(Jobcard.time_in.desc()).all()

    return render_template('dashboard.html',
                           jobs=jobs,
                           active_count=active_count,
                           completed_count=completed_count,
                           current_filter=status_filter)


@app.route('/new_job', methods=['GET', 'POST'])
@login_required
def new_job():
    if request.method == 'POST':
        site_name = request.form.get('site_name')
        address = request.form.get('address')
        description = request.form.get('description')
        if not site_name:
            flash('Site name is required', 'error')
        else:
            job = Jobcard(
                site_name=site_name,
                address=address,
                description=description,
                technician_id=current_user.id,
                status='Active',
                time_in=datetime.utcnow()
            )
            db.session.add(job)
            db.session.commit()
            return redirect(url_for('dashboard'))
    return render_template('new_job.html')


@app.route('/edit_job/<int:job_id>', methods=['GET', 'POST'])
@login_required
def edit_job(job_id):
    job = Jobcard.query.get_or_404(job_id)
    if job.technician_id != current_user.id:
        flash('Not authorized', 'error')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        job.site_name = request.form.get('site_name') or job.site_name
        job.address = request.form.get('address')
        job.description = request.form.get('description')
        db.session.commit()
        return redirect(url_for('dashboard'))

    return render_template('edit_job.html', job=job)


@app.route('/toggle_status/<int:job_id>')
@login_required
def toggle_status(job_id):
    job = Jobcard.query.get_or_404(job_id)
    if job.technician_id != current_user.id:
        flash('Not authorized', 'error')
        return redirect(url_for('dashboard'))

    if job.status == 'Active':
        now = datetime.utcnow()
        if job.time_in:
            job.accumulated_seconds += int((now - job.time_in).total_seconds())
        job.time_out = now
        job.status = 'Completed'
    else:
        job.status = 'Active'
        job.time_in = datetime.utcnow()
        job.time_out = None

    db.session.commit()
    return redirect(url_for('dashboard'))


@app.route('/save_job', methods=['POST'])
@login_required
def save_job():
    job_id = request.form.get('job_id')
    job = Jobcard.query.get_or_404(job_id)

    if job.technician_id != current_user.id:
        flash('Not authorized', 'error')
        return redirect(url_for('dashboard'))

    job.description = request.form.get('description', '').strip()

    materials = [
        item.strip() for item in request.form.getlist('material[]')
        if item and item.strip()
    ]
    job.materials = ", ".join(materials) if materials else None

    signature_data = request.form.get('signature_data', '').strip()
    job.signature_data = signature_data or None

    db.session.commit()

    flash('Job completed and synced.', 'success')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin_user = User(username='admin')
            admin_user.set_password('password')
            db.session.add(admin_user)
            db.session.commit()
    app.run(debug=True)