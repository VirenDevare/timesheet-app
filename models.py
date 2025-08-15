from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from extensions import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(10), default='employee')  # 'employee' or 'employer'
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    email = db.Column(db.String(150), unique=True, nullable=False)

class Timesheet(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    clock_in = db.Column(db.DateTime)
    clock_out = db.Column(db.DateTime)
    total_hours = db.Column(db.Float)
    break_hours = db.Column(db.Float, default=0)
    week_start = db.Column(db.Date)
    status = db.Column(db.String(10), default='pending')
    reviewer_comment = db.Column(db.String(255))
    overtime_hours = db.Column(db.Float, default=0)
    is_overtime = db.Column(db.Boolean, default=False)

    user = db.relationship('User', backref='timesheets')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
