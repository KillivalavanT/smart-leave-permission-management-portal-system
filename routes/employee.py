"""
Employee Routes - Dashboard, Leave Management, Profile
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from models import db, User, LeaveRequest, LeaveBalance, Notification
from config import Config
from datetime import datetime, date
from functools import wraps

employee_bp = Blueprint('employee', __name__)

def employee_required(f):
    """Decorator to ensure user is an employee"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.is_manager():
            flash('Access denied.', 'danger')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated_function


@employee_bp.route('/dashboard')
@login_required
@employee_required
def dashboard():
    """Employee dashboard"""
    # Get leave balances
    balances = current_user.get_all_balances()
    
    # Get recent leave requests
    recent_requests = LeaveRequest.query.filter_by(user_id=current_user.id)\
        .order_by(LeaveRequest.created_at.desc()).limit(5).all()
    
    # Get stats
    total_leaves = LeaveRequest.query.filter_by(user_id=current_user.id).count()
    pending_leaves = LeaveRequest.query.filter_by(user_id=current_user.id, status='pending').count()
    approved_leaves = LeaveRequest.query.filter_by(user_id=current_user.id, status='approved').count()
    
    # Calculate total available days
    total_available = sum(b.available_days for b in balances)
    
    return render_template('employee/dashboard.html',
                         balances=balances,
                         recent_requests=recent_requests,
                         total_leaves=total_leaves,
                         pending_leaves=pending_leaves,
                         approved_leaves=approved_leaves,
                         total_available=total_available,
                         leave_types=Config.LEAVE_TYPES)


@employee_bp.route('/apply-leave', methods=['GET', 'POST'])
@login_required
@employee_required
def apply_leave():
    """Apply for leave"""
    if request.method == 'POST':
        leave_type = request.form.get('leave_type')
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        reason = request.form.get('reason', '').strip()
        generated_letter = request.form.get('generated_letter', '')
        
        # Validation
        errors = []
        
        if not leave_type or leave_type not in Config.LEAVE_TYPES:
            errors.append('Please select a valid leave type.')
        
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d').date()
            end = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            if start > end:
                errors.append('End date cannot be before start date.')
            
            if start < date.today():
                errors.append('Start date cannot be in the past.')
            
            total_days = (end - start).days + 1
            
        except (ValueError, TypeError):
            errors.append('Please enter valid dates.')
            total_days = 0
        
        if not reason or len(reason) < 10:
            errors.append('Please provide a detailed reason (at least 10 characters).')
        
        # Check leave balance
        if leave_type and total_days > 0:
            balance = current_user.get_leave_balance(leave_type)
            if balance and balance.available_days < total_days:
                errors.append(f'Insufficient leave balance. Available: {balance.available_days} days')
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('employee/apply_leave.html', 
                                 leave_types=Config.LEAVE_TYPES)
        
        # Create leave request
        leave_request = LeaveRequest(
            request_id=LeaveRequest.generate_request_id(),
            user_id=current_user.id,
            leave_type=leave_type,
            start_date=start,
            end_date=end,
            total_days=total_days,
            reason=reason,
            generated_letter=generated_letter,
            status='pending'
        )
        
        db.session.add(leave_request)
        db.session.commit()
        
        # Notify manager
        if current_user.manager_id:
            notify_manager(current_user.manager_id, leave_request)
        
        flash(f'Leave request {leave_request.request_id} submitted successfully!', 'success')
        return redirect(url_for('employee.leave_history'))
    
    return render_template('employee/apply_leave.html', 
                         leave_types=Config.LEAVE_TYPES)


@employee_bp.route('/leave-history')
@login_required
@employee_required
def leave_history():
    """View leave history"""
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', '')
    
    query = LeaveRequest.query.filter_by(user_id=current_user.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    leaves = query.order_by(LeaveRequest.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    return render_template('employee/leave_history.html',
                         leaves=leaves,
                         status_filter=status_filter,
                         leave_status=Config.LEAVE_STATUS)


@employee_bp.route('/leave/<int:leave_id>')
@login_required
@employee_required
def view_leave(leave_id):
    """View leave request details"""
    leave = LeaveRequest.query.get_or_404(leave_id)
    
    if leave.user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('employee.leave_history'))
    
    return render_template('employee/view_leave.html',
                         leave=leave,
                         leave_types=Config.LEAVE_TYPES)


@employee_bp.route('/leave/<int:leave_id>/cancel', methods=['POST'])
@login_required
@employee_required
def cancel_leave(leave_id):
    """Cancel a pending leave request"""
    leave = LeaveRequest.query.get_or_404(leave_id)
    
    if leave.user_id != current_user.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('employee.leave_history'))
    
    if not leave.can_cancel():
        flash('This leave request cannot be cancelled.', 'danger')
        return redirect(url_for('employee.view_leave', leave_id=leave_id))
    
    leave.status = 'cancelled'
    db.session.commit()
    
    flash('Leave request cancelled successfully.', 'success')
    return redirect(url_for('employee.leave_history'))


@employee_bp.route('/leave-balance')
@login_required
@employee_required
def leave_balance():
    """View leave balance"""
    balances = current_user.get_all_balances()
    
    # Get usage history
    year = date.today().year
    usage = db.session.query(
        LeaveRequest.leave_type,
        db.func.sum(LeaveRequest.total_days)
    ).filter(
        LeaveRequest.user_id == current_user.id,
        LeaveRequest.status == 'approved',
        db.extract('year', LeaveRequest.start_date) == year
    ).group_by(LeaveRequest.leave_type).all()
    
    usage_dict = dict(usage)
    
    return render_template('employee/leave_balance.html',
                         balances=balances,
                         usage=usage_dict,
                         leave_types=Config.LEAVE_TYPES)


@employee_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@employee_required
def profile():
    """View and edit profile"""
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        designation = request.form.get('designation', '').strip()
        
        # Update password if provided
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if current_password and new_password:
            if not current_user.check_password(current_password):
                flash('Current password is incorrect.', 'danger')
            elif len(new_password) < 8:
                flash('New password must be at least 8 characters.', 'danger')
            elif new_password != confirm_password:
                flash('New passwords do not match.', 'danger')
            else:
                current_user.set_password(new_password)
                flash('Password updated successfully.', 'success')
        
        current_user.phone = phone
        current_user.designation = designation
        db.session.commit()
        
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('employee.profile'))
    
    return render_template('employee/profile.html')


@employee_bp.route('/profile/upload-avatar', methods=['POST'])
@login_required
@employee_required
def upload_avatar():
    """Upload profile photo"""
    import os
    from werkzeug.utils import secure_filename
    from flask import current_app
    
    if 'avatar' not in request.files:
        flash('No file selected.', 'danger')
        return redirect(url_for('employee.profile'))
    
    file = request.files['avatar']
    
    if file.filename == '':
        flash('No file selected.', 'danger')
        return redirect(url_for('employee.profile'))
    
    # Check file extension
    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    file_ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    
    if file_ext not in allowed_extensions:
        flash('Invalid file type. Please upload an image (PNG, JPG, JPEG, GIF, WEBP).', 'danger')
        return redirect(url_for('employee.profile'))
    
    # Create upload directory if it doesn't exist
    upload_dir = os.path.join(current_app.static_folder, 'uploads', 'avatars')
    os.makedirs(upload_dir, exist_ok=True)
    
    # Generate unique filename
    filename = f"avatar_{current_user.id}_{int(datetime.utcnow().timestamp())}.{file_ext}"
    filename = secure_filename(filename)
    
    # Delete old avatar if exists
    if current_user.avatar:
        old_avatar_path = os.path.join(upload_dir, current_user.avatar)
        if os.path.exists(old_avatar_path):
            os.remove(old_avatar_path)
    
    # Save the file
    file_path = os.path.join(upload_dir, filename)
    file.save(file_path)
    
    # Update user avatar
    current_user.avatar = filename
    db.session.commit()
    
    flash('Profile photo updated successfully!', 'success')
    return redirect(url_for('employee.profile'))


@employee_bp.route('/notifications')
@login_required
@employee_required
def notifications():
    """View notifications"""
    page = request.args.get('page', 1, type=int)
    
    notifs = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    return render_template('employee/notifications.html', notifications=notifs)


@employee_bp.route('/notifications/mark-read/<int:notif_id>', methods=['POST'])
@login_required
@employee_required
def mark_notification_read(notif_id):
    """Mark notification as read"""
    notif = Notification.query.get_or_404(notif_id)
    
    if notif.user_id != current_user.id:
        return jsonify({'error': 'Access denied'}), 403
    
    notif.mark_as_read()
    return jsonify({'success': True})


@employee_bp.route('/notifications/mark-all-read', methods=['POST'])
@login_required
@employee_required
def mark_all_notifications_read():
    """Mark all notifications as read"""
    Notification.query.filter_by(user_id=current_user.id, is_read=False)\
        .update({'is_read': True})
    db.session.commit()
    
    return jsonify({'success': True})


# Helper functions
def notify_manager(manager_id, leave_request):
    """Send notification to manager about new leave request"""
    notification = Notification(
        user_id=manager_id,
        title='New Leave Request',
        message=f'{leave_request.employee.full_name} has submitted a leave request ({leave_request.request_id})',
        type='info',
        link=url_for('admin.view_request', request_id=leave_request.id)
    )
    db.session.add(notification)
    db.session.commit()
