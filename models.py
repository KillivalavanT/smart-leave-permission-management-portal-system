"""
Database Models for Leave Management System
Enterprise Edition
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(UserMixin, db.Model):
    """User model for employees and managers"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(20), unique=True, nullable=False)  # EMP001, MGR001
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    
    # Personal Info
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20))
    avatar = db.Column(db.String(255))
    
    # Work Info
    department = db.Column(db.String(100), nullable=False)
    designation = db.Column(db.String(100))
    role = db.Column(db.String(20), nullable=False, default='employee')  # employee, manager
    joining_date = db.Column(db.Date, default=date.today)
    
    # Manager relationship
    manager_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Status
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    manager = db.relationship('User', remote_side=[id], backref='team_members')
    leave_requests = db.relationship('LeaveRequest', backref='employee', lazy='dynamic',
                                     foreign_keys='LeaveRequest.user_id',
                                     primaryjoin='User.id==LeaveRequest.user_id')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic',
                                    foreign_keys='Notification.user_id')
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    @property
    def initials(self):
        return f"{self.first_name[0]}{self.last_name[0]}".upper()
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_manager(self):
        return self.role == 'manager'
    
    def is_admin(self):
        return self.role == 'manager'  # Managers are admins
    
    def can_approve(self):
        return self.role == 'manager'
    
    def get_leave_balance(self, leave_type, year=None):
        if year is None:
            year = date.today().year
        balance = LeaveBalance.query.filter_by(
            user_id=self.id,
            leave_type=leave_type,
            year=year
        ).first()
        return balance
    
    def get_all_balances(self, year=None):
        if year is None:
            year = date.today().year
        return LeaveBalance.query.filter_by(user_id=self.id, year=year).all()
    
    def get_pending_requests_count(self):
        """Get count of leave requests pending approval (for managers)"""
        if not self.is_manager():
            return 0
        return LeaveRequest.query.join(User, LeaveRequest.user_id == User.id).filter(
            User.manager_id == self.id,
            LeaveRequest.status == 'pending'
        ).count()
    
    def get_unread_notifications_count(self):
        return Notification.query.filter_by(user_id=self.id, is_read=False).count()
    
    def __repr__(self):
        return f'<User {self.employee_id}: {self.full_name}>'


class LeaveRequest(db.Model):
    """Leave request model"""
    __tablename__ = 'leave_requests'
    
    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.String(20), unique=True, nullable=False)  # LR-2026-0001
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Leave details
    leave_type = db.Column(db.String(50), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    total_days = db.Column(db.Float, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    
    # AI generated letter
    generated_letter = db.Column(db.Text)
    
    # Supporting document
    attachment = db.Column(db.String(255))
    
    # Status: pending, approved, rejected, cancelled
    status = db.Column(db.String(20), default='pending')
    
    # Approval info
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    approval_date = db.Column(db.DateTime)
    approval_remarks = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    approver = db.relationship('User', foreign_keys=[approved_by])
    
    @staticmethod
    def generate_request_id():
        year = date.today().year
        last_request = LeaveRequest.query.filter(
            LeaveRequest.request_id.like(f'LR-{year}-%')
        ).order_by(LeaveRequest.id.desc()).first()
        
        if last_request:
            last_num = int(last_request.request_id.split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        
        return f"LR-{year}-{new_num:04d}"
    
    def get_status_badge(self):
        from config import Config
        return Config.LEAVE_STATUS.get(self.status, {})
    
    def can_cancel(self):
        return self.status == 'pending'
    
    def can_edit(self):
        return self.status == 'pending'
    
    def __repr__(self):
        return f'<LeaveRequest {self.request_id}>'


class LeaveBalance(db.Model):
    """Leave balance for each user per year"""
    __tablename__ = 'leave_balances'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    leave_type = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    
    total_days = db.Column(db.Float, default=0)
    used_days = db.Column(db.Float, default=0)
    
    @property
    def available_days(self):
        return self.total_days - self.used_days
    
    @property
    def usage_percentage(self):
        if self.total_days == 0:
            return 0
        return round((self.used_days / self.total_days) * 100, 1)
    
    user = db.relationship('User', backref='leave_balances')
    
    def __repr__(self):
        return f'<LeaveBalance {self.leave_type}: {self.available_days} days>'


class Notification(db.Model):
    """Notification model"""
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(20), default='info')  # info, success, warning, danger
    link = db.Column(db.String(255))
    
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def mark_as_read(self):
        self.is_read = True
        db.session.commit()
    
    def __repr__(self):
        return f'<Notification {self.id}: {self.title}>'


class ActivityLog(db.Model):
    """Activity log for audit trail"""
    __tablename__ = 'activity_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    action = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(255))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='activities')
    
    def __repr__(self):
        return f'<ActivityLog {self.action}>'
