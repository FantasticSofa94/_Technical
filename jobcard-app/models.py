from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

from werkzeug.security import generate_password_hash, check_password_hash

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    

class Jobcard(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    site_name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200))
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='Active', nullable=False)
    technician_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Timestamps & Accumulator
    time_in = db.Column(db.DateTime, default=datetime.utcnow, nullable=False) # Start of current session
    time_out = db.Column(db.DateTime, nullable=True)                         # End of current session
    accumulated_seconds = db.Column(db.Integer, default=0, nullable=False)   # Stores completed past sessions
    
    # Relationships
    materials = db.relationship('Material', backref='job', lazy=True)
    signature_data = db.Column(db.Text, nullable=True)

    @property
    def time_spent(self):
        """Calculates total accumulated time spent across all sessions."""
        total_sec = self.accumulated_seconds
        
        # If the job is currently active, add the live tracking seconds of this session
        if self.status == 'Active' and self.time_in:
            current_session_duration = datetime.utcnow() - self.time_in
            total_sec += int(current_session_duration.total_seconds())
            
        # Convert total running seconds to hours and minutes
        hours = total_sec // 3600
        minutes = (total_sec % 3600) // 60
        
        if hours > 0:
            return f"{hours}h {minutes}m"
        return f"{minutes}m"
        

class Material(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Float, default=1.0)
    job_id = db.Column(db.Integer, db.ForeignKey('jobcard.id'), nullable=False)