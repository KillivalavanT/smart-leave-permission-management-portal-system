"""
Authentication Routes - Separate paths for Employee and Admin
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User, LeaveBalance, ActivityLog
from config import Config
from datetime import datetime

auth_bp = Blueprint('auth', __name__)

# ==================== EMPLOYEE AUTH ====================

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Employee login page"""
    if current_user.is_authenticated:
        if current_user.is_manager():
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('employee.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('Your account has been deactivated. Please contact HR.', 'danger')
                return redirect(url_for('auth.login'))
            
            # Check if employee trying to login through employee portal
            if user.is_manager():
                flash('Please use the admin portal to login.', 'warning')
                return redirect(url_for('auth.admin_login'))
            
            login_user(user, remember=remember)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            # Log activity
            log_activity(user.id, 'LOGIN', f'Employee {user.full_name} logged in')
            
            flash(f'Welcome back, {user.first_name}!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('employee.dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
            log_activity(None, 'FAILED_LOGIN', f'Failed login attempt for {email}')
    
    return render_template('auth/login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Employee registration - Only employees can self-register"""
    if current_user.is_authenticated:
        return redirect(url_for('employee.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '')
        designation = request.form.get('designation', '').strip()
        
        # Validation
        errors = []
        
        if not email or '@' not in email:
            errors.append('Please enter a valid email address.')
        
        if User.query.filter_by(email=email).first():
            errors.append('This email is already registered.')
        
        if len(password) < 8:
            errors.append('Password must be at least 8 characters long.')
        
        if password != confirm_password:
            errors.append('Passwords do not match.')
        
        if not first_name or not last_name:
            errors.append('Please enter your full name.')
        
        if not department:
            errors.append('Please select your department.')
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('auth/register.html', departments=Config.DEPARTMENTS)
        
        # Generate employee ID
        emp_count = User.query.filter_by(role='employee').count()
        employee_id = f"EMP{emp_count + 1001:04d}"
        
        # Create user
        user = User(
            employee_id=employee_id,
            email=email,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            department=department,
            designation=designation,
            role='employee'
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        # Create leave balances for current year
        create_leave_balances(user.id)
        
        # Log activity
        log_activity(user.id, 'REGISTER', f'New employee {user.full_name} registered')
        
        flash('Registration successful! Please login with your credentials.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/register.html', departments=Config.DEPARTMENTS)


# ==================== ADMIN AUTH ====================

@auth_bp.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Admin/Manager login page - Separate from employee login"""
    if current_user.is_authenticated:
        if current_user.is_manager():
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('employee.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('Your account has been deactivated.', 'danger')
                return redirect(url_for('auth.admin_login'))
            
            if not user.is_manager():
                flash('Access denied. This portal is for managers only.', 'danger')
                return redirect(url_for('auth.login'))
            
            login_user(user, remember=remember)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            log_activity(user.id, 'ADMIN_LOGIN', f'Manager {user.full_name} logged in')
            
            flash(f'Welcome back, {user.first_name}!', 'success')
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Invalid credentials.', 'danger')
            log_activity(None, 'FAILED_ADMIN_LOGIN', f'Failed admin login for {email}')
    
    return render_template('auth/admin_login.html')


@auth_bp.route('/admin/setup', methods=['GET', 'POST'])
def admin_setup():
    """First-time admin setup with secret code"""
    # Check if any manager exists
    manager_exists = User.query.filter_by(role='manager').first()
    if manager_exists:
        flash('Admin setup is already complete.', 'info')
        return redirect(url_for('auth.admin_login'))
    
    if request.method == 'POST':
        secret_code = request.form.get('secret_code', '')
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        
        # Validate secret code
        if secret_code != Config.ADMIN_SECRET_CODE:
            flash('Invalid setup code. Contact system administrator.', 'danger')
            return redirect(url_for('auth.admin_setup'))
        
        # Validation
        errors = []
        
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered.')
        
        if len(password) < 8:
            errors.append('Password must be at least 8 characters.')
        
        if password != confirm_password:
            errors.append('Passwords do not match.')
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return redirect(url_for('auth.admin_setup'))
        
        # Create first manager
        user = User(
            employee_id='MGR0001',
            email=email,
            first_name=first_name,
            last_name=last_name,
            department='Management',
            designation='System Administrator',
            role='manager'
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        log_activity(user.id, 'ADMIN_SETUP', 'First admin account created')
        
        flash('Admin account created successfully! Please login.', 'success')
        return redirect(url_for('auth.admin_login'))
    
    return render_template('auth/admin_setup.html')


# ==================== COMMON ====================

@auth_bp.route('/logout')
@login_required
def logout():
    """Logout user"""
    user_name = current_user.full_name
    is_manager = current_user.is_manager()
    
    log_activity(current_user.id, 'LOGOUT', f'{user_name} logged out')
    
    logout_user()
    flash('You have been logged out successfully.', 'info')
    
    if is_manager:
        return redirect(url_for('auth.admin_login'))
    return redirect(url_for('auth.login'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Password reset request"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        user = User.query.filter_by(email=email).first()
        
        if user:
            # In production, send email with reset link
            flash('If this email exists, you will receive password reset instructions.', 'info')
            log_activity(user.id, 'PASSWORD_RESET_REQUEST', f'Password reset requested for {email}')
        else:
            # Same message for security
            flash('If this email exists, you will receive password reset instructions.', 'info')
    
    return render_template('auth/forgot_password.html')


# ==================== HELPER FUNCTIONS ====================

def create_leave_balances(user_id):
    """Create leave balances for a new user"""
    from datetime import date
    year = date.today().year
    
    for leave_type, details in Config.LEAVE_TYPES.items():
        balance = LeaveBalance(
            user_id=user_id,
            leave_type=leave_type,
            year=year,
            total_days=details['annual_quota'],
            used_days=0
        )
        db.session.add(balance)
    
    db.session.commit()


def log_activity(user_id, action, description):
    """Log user activity"""
    try:
        log = ActivityLog(
            user_id=user_id,
            action=action,
            description=description,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string[:255] if request.user_agent.string else None
        )
        db.session.add(log)
        db.session.commit()
    except Exception:
        pass  # Don't fail on logging errors
