"""
Admin/Manager Routes - Staff Management, Approvals, Reports
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from models import db, User, LeaveRequest, LeaveBalance, Notification, ActivityLog
from config import Config
from datetime import datetime, date, timedelta
from functools import wraps

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    """Decorator to ensure user is a manager/admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_manager():
            flash('Access denied. Manager privileges required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


# ==================== DASHBOARD ====================

@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Admin dashboard with overview"""
    # Stats
    total_employees = User.query.filter_by(role='employee', is_active=True).count()
    total_managers = User.query.filter_by(role='manager', is_active=True).count()
    
    pending_requests = LeaveRequest.query.filter_by(status='pending').count()
    today_on_leave = LeaveRequest.query.filter(
        LeaveRequest.status == 'approved',
        LeaveRequest.start_date <= date.today(),
        LeaveRequest.end_date >= date.today()
    ).count()
    
    # Recent requests
    recent_requests = LeaveRequest.query.filter_by(status='pending')\
        .order_by(LeaveRequest.created_at.desc()).limit(5).all()
    
    # Monthly stats
    this_month = date.today().replace(day=1)
    monthly_approved = LeaveRequest.query.filter(
        LeaveRequest.status == 'approved',
        LeaveRequest.created_at >= this_month
    ).count()
    
    monthly_rejected = LeaveRequest.query.filter(
        LeaveRequest.status == 'rejected',
        LeaveRequest.created_at >= this_month
    ).count()
    
    # Department-wise leave count
    dept_stats = db.session.query(
        User.department,
        db.func.count(LeaveRequest.id)
    ).join(LeaveRequest, User.id == LeaveRequest.user_id).filter(
        LeaveRequest.status == 'approved',
        LeaveRequest.start_date >= this_month
    ).group_by(User.department).all()
    
    # Recent activity
    recent_activity = ActivityLog.query.order_by(
        ActivityLog.created_at.desc()
    ).limit(10).all()
    
    return render_template('admin/dashboard.html',
                         total_employees=total_employees,
                         total_managers=total_managers,
                         pending_requests=pending_requests,
                         today_on_leave=today_on_leave,
                         recent_requests=recent_requests,
                         monthly_approved=monthly_approved,
                         monthly_rejected=monthly_rejected,
                         dept_stats=dept_stats,
                         recent_activity=recent_activity)


# ==================== LEAVE APPROVALS ====================

@admin_bp.route('/requests')
@login_required
@admin_required
def pending_requests():
    """View all pending leave requests"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'pending')
    department = request.args.get('department', '')
    
    query = LeaveRequest.query.join(User, LeaveRequest.user_id == User.id)
    
    if status:
        query = query.filter(LeaveRequest.status == status)
    
    if department:
        query = query.filter(User.department == department)
    
    requests = query.order_by(LeaveRequest.created_at.desc())\
        .paginate(page=page, per_page=15, error_out=False)
    
    return render_template('admin/requests.html',
                         requests=requests,
                         status=status,
                         department=department,
                         departments=Config.DEPARTMENTS,
                         leave_status=Config.LEAVE_STATUS)


@admin_bp.route('/request/<int:request_id>')
@login_required
@admin_required
def view_request(request_id):
    """View leave request details"""
    leave_request = LeaveRequest.query.get_or_404(request_id)
    
    # Get employee's leave balance
    balance = LeaveBalance.query.filter_by(
        user_id=leave_request.user_id,
        leave_type=leave_request.leave_type,
        year=date.today().year
    ).first()
    
    # Get employee's recent leaves
    recent_leaves = LeaveRequest.query.filter(
        LeaveRequest.user_id == leave_request.user_id,
        LeaveRequest.id != request_id
    ).order_by(LeaveRequest.created_at.desc()).limit(5).all()
    
    return render_template('admin/view_request.html',
                         req=leave_request,
                         balance=balance,
                         recent_leaves=recent_leaves,
                         leave_types=Config.LEAVE_TYPES)


@admin_bp.route('/request/<int:request_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_request(request_id):
    """Approve a leave request"""
    leave_request = LeaveRequest.query.get_or_404(request_id)
    remarks = request.form.get('remarks', '').strip()
    
    if leave_request.status != 'pending':
        flash('This request has already been processed.', 'warning')
        return redirect(url_for('admin.view_request', request_id=request_id))
    
    # Update request
    leave_request.status = 'approved'
    leave_request.approved_by = current_user.id
    leave_request.approval_date = datetime.utcnow()
    leave_request.approval_remarks = remarks
    
    # Update leave balance
    balance = LeaveBalance.query.filter_by(
        user_id=leave_request.user_id,
        leave_type=leave_request.leave_type,
        year=date.today().year
    ).first()
    
    if balance:
        balance.used_days += leave_request.total_days
    
    db.session.commit()
    
    # Notify employee
    notify_employee(leave_request.user_id, leave_request, 'approved', remarks)
    
    # Log activity
    log_activity(current_user.id, 'APPROVE_LEAVE', 
                f'Approved leave request {leave_request.request_id}')
    
    flash(f'Leave request {leave_request.request_id} approved successfully.', 'success')
    return redirect(url_for('admin.pending_requests'))


@admin_bp.route('/request/<int:request_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_request(request_id):
    """Reject a leave request"""
    leave_request = LeaveRequest.query.get_or_404(request_id)
    remarks = request.form.get('remarks', '').strip()
    
    if leave_request.status != 'pending':
        flash('This request has already been processed.', 'warning')
        return redirect(url_for('admin.view_request', request_id=request_id))
    
    if not remarks:
        flash('Please provide a reason for rejection.', 'danger')
        return redirect(url_for('admin.view_request', request_id=request_id))
    
    # Update request
    leave_request.status = 'rejected'
    leave_request.approved_by = current_user.id
    leave_request.approval_date = datetime.utcnow()
    leave_request.approval_remarks = remarks
    
    db.session.commit()
    
    # Notify employee
    notify_employee(leave_request.user_id, leave_request, 'rejected', remarks)
    
    # Log activity
    log_activity(current_user.id, 'REJECT_LEAVE', 
                f'Rejected leave request {leave_request.request_id}')
    
    flash(f'Leave request {leave_request.request_id} rejected.', 'info')
    return redirect(url_for('admin.pending_requests'))


# ==================== EMPLOYEE MANAGEMENT ====================

@admin_bp.route('/employees')
@login_required
@admin_required
def employees():
    """List all employees"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    department = request.args.get('department', '')
    
    query = User.query.filter_by(role='employee')
    
    if search:
        query = query.filter(
            db.or_(
                User.first_name.ilike(f'%{search}%'),
                User.last_name.ilike(f'%{search}%'),
                User.email.ilike(f'%{search}%'),
                User.employee_id.ilike(f'%{search}%')
            )
        )
    
    if department:
        query = query.filter_by(department=department)
    
    employees = query.order_by(User.created_at.desc())\
        .paginate(page=page, per_page=15, error_out=False)
    
    return render_template('admin/employees.html',
                         employees=employees,
                         search=search,
                         department=department,
                         departments=Config.DEPARTMENTS)


@admin_bp.route('/employee/<int:emp_id>')
@login_required
@admin_required
def view_employee(emp_id):
    """View employee details"""
    employee = User.query.get_or_404(emp_id)
    
    # Get leave balances
    leave_balances = LeaveBalance.query.filter_by(
        user_id=emp_id,
        year=date.today().year
    ).all()
    
    # Get leave history
    leave_requests = LeaveRequest.query.filter_by(user_id=emp_id)\
        .order_by(LeaveRequest.created_at.desc()).all()
    
    return render_template('admin/view_employee.html',
                         employee=employee,
                         leave_balances=leave_balances,
                         leave_requests=leave_requests,
                         leave_types=Config.LEAVE_TYPES)


@admin_bp.route('/employee/<int:emp_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_employee(emp_id):
    """Edit employee details"""
    employee = User.query.get_or_404(emp_id)
    
    if request.method == 'POST':
        employee.first_name = request.form.get('first_name', '').strip()
        employee.last_name = request.form.get('last_name', '').strip()
        employee.phone = request.form.get('phone', '').strip()
        employee.department = request.form.get('department', '')
        employee.designation = request.form.get('designation', '').strip()
        employee.is_active = request.form.get('is_active') == '1'
        
        # Update manager
        manager_id = request.form.get('manager_id')
        if manager_id:
            employee.manager_id = int(manager_id)
        else:
            employee.manager_id = None
        
        # Update password if provided
        new_password = request.form.get('new_password', '').strip()
        if new_password and len(new_password) >= 8:
            employee.set_password(new_password)
        
        # Update leave balances
        for leave_type in Config.LEAVE_TYPES.keys():
            balance_value = request.form.get(f'balance_{leave_type}')
            if balance_value is not None:
                balance = LeaveBalance.query.filter_by(
                    user_id=emp_id,
                    leave_type=leave_type,
                    year=date.today().year
                ).first()
                if balance:
                    balance.used_days = balance.total_days - int(balance_value)
        
        db.session.commit()
        
        log_activity(current_user.id, 'EDIT_EMPLOYEE', 
                    f'Updated employee {employee.employee_id}')
        
        flash('Employee updated successfully.', 'success')
        return redirect(url_for('admin.view_employee', emp_id=emp_id))
    
    managers = User.query.filter_by(role='manager', is_active=True).all()
    leave_balances = LeaveBalance.query.filter_by(
        user_id=emp_id,
        year=date.today().year
    ).all()
    
    return render_template('admin/edit_employee.html',
                         employee=employee,
                         managers=managers,
                         leave_balances=leave_balances,
                         departments=Config.DEPARTMENTS)


@admin_bp.route('/employee/<int:emp_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_employee_status(emp_id):
    """Activate/Deactivate employee"""
    employee = User.query.get_or_404(emp_id)
    
    employee.is_active = not employee.is_active
    db.session.commit()
    
    status = 'activated' if employee.is_active else 'deactivated'
    log_activity(current_user.id, 'TOGGLE_EMPLOYEE_STATUS', 
                f'Employee {employee.employee_id} {status}')
    
    flash(f'Employee {status} successfully.', 'success')
    return redirect(url_for('admin.employees'))


@admin_bp.route('/employee/<int:emp_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_employee(emp_id):
    """Delete an employee permanently"""
    employee = User.query.get_or_404(emp_id)
    
    if employee.role == 'manager':
        flash('Cannot delete managers from this page.', 'danger')
        return redirect(url_for('admin.employees'))
    
    emp_name = employee.full_name
    emp_id_str = employee.employee_id
    
    # Delete related records
    LeaveRequest.query.filter_by(user_id=emp_id).delete()
    LeaveBalance.query.filter_by(user_id=emp_id).delete()
    Notification.query.filter_by(user_id=emp_id).delete()
    
    db.session.delete(employee)
    db.session.commit()
    
    log_activity(current_user.id, 'DELETE_EMPLOYEE', 
                f'Deleted employee {emp_id_str} - {emp_name}')
    
    flash(f'Employee {emp_name} deleted successfully.', 'success')
    return redirect(url_for('admin.employees'))


# ==================== MANAGER/STAFF MANAGEMENT ====================

@admin_bp.route('/managers')
@login_required
@admin_required
def managers():
    """List all managers"""
    page = request.args.get('page', 1, type=int)
    
    managers = User.query.filter_by(role='manager')\
        .order_by(User.created_at.desc())\
        .paginate(page=page, per_page=15, error_out=False)
    
    return render_template('admin/managers.html', managers=managers)


@admin_bp.route('/manager/<int:mgr_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_manager(mgr_id):
    """Delete a manager permanently"""
    manager = User.query.get_or_404(mgr_id)
    
    if manager.id == current_user.id:
        flash('You cannot delete your own account!', 'danger')
        return redirect(url_for('admin.managers'))
    
    if manager.role != 'manager':
        flash('Invalid manager.', 'danger')
        return redirect(url_for('admin.managers'))
    
    mgr_name = manager.full_name
    mgr_id_str = manager.employee_id
    
    # Update employees who have this manager
    User.query.filter_by(manager_id=mgr_id).update({'manager_id': None})
    
    # Delete related records
    Notification.query.filter_by(user_id=mgr_id).delete()
    ActivityLog.query.filter_by(user_id=mgr_id).delete()
    
    db.session.delete(manager)
    db.session.commit()
    
    log_activity(current_user.id, 'DELETE_MANAGER', 
                f'Deleted manager {mgr_id_str} - {mgr_name}')
    
    flash(f'Manager {mgr_name} deleted successfully.', 'success')
    return redirect(url_for('admin.managers'))


@admin_bp.route('/add-manager', methods=['GET', 'POST'])
@login_required
@admin_required
def add_manager():
    """Add new manager/admin"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '')
        designation = request.form.get('designation', '').strip()
        
        # Validation
        errors = []
        
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered.')
        
        if len(password) < 8:
            errors.append('Password must be at least 8 characters.')
        
        if not first_name or not last_name:
            errors.append('Please enter full name.')
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return render_template('admin/add_manager.html', 
                                 departments=Config.DEPARTMENTS)
        
        # Generate manager ID
        mgr_count = User.query.filter_by(role='manager').count()
        employee_id = f"MGR{mgr_count + 1:04d}"
        
        # Create manager
        manager = User(
            employee_id=employee_id,
            email=email,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            department=department,
            designation=designation,
            role='manager'
        )
        manager.set_password(password)
        
        db.session.add(manager)
        db.session.commit()
        
        log_activity(current_user.id, 'ADD_MANAGER', 
                    f'Created new manager {employee_id}')
        
        flash(f'Manager {manager.full_name} created successfully.', 'success')
        return redirect(url_for('admin.managers'))
    
    return render_template('admin/add_manager.html', 
                         departments=Config.DEPARTMENTS)


# ==================== REPORTS ====================

@admin_bp.route('/reports')
@login_required
@admin_required
def reports():
    """Leave reports and analytics"""
    year = request.args.get('year', date.today().year, type=int)
    from_date = request.args.get('from_date', '')
    to_date = request.args.get('to_date', '')
    department = request.args.get('department', '')
    
    # Base query
    query = LeaveRequest.query.join(User, LeaveRequest.user_id == User.id)
    
    if from_date:
        query = query.filter(LeaveRequest.start_date >= from_date)
    if to_date:
        query = query.filter(LeaveRequest.end_date <= to_date)
    if department:
        query = query.filter(User.department == department)
    
    # Overall stats
    total_requests = query.count()
    approved = query.filter(LeaveRequest.status == 'approved').count()
    rejected = query.filter(LeaveRequest.status == 'rejected').count()
    total_days = db.session.query(db.func.sum(LeaveRequest.total_days))\
        .filter(LeaveRequest.status == 'approved').scalar() or 0
    
    # Leave type distribution
    type_data_raw = db.session.query(
        LeaveRequest.leave_type,
        db.func.count(LeaveRequest.id)
    ).filter(
        LeaveRequest.status == 'approved'
    ).group_by(LeaveRequest.leave_type).all()
    
    total_by_type = sum([t[1] for t in type_data_raw]) or 1
    by_type = [{'type': t[0], 'count': t[1], 'percentage': round(t[1] / total_by_type * 100)} for t in type_data_raw]
    
    # Department-wise distribution
    dept_data_raw = db.session.query(
        User.department,
        db.func.count(LeaveRequest.id)
    ).join(LeaveRequest, User.id == LeaveRequest.user_id).filter(
        LeaveRequest.status == 'approved'
    ).group_by(User.department).all()
    
    total_by_dept = sum([d[1] for d in dept_data_raw]) or 1
    by_department = [{'department': d[0], 'count': d[1], 'percentage': round(d[1] / total_by_dept * 100)} for d in dept_data_raw]
    
    # Monthly trend (last 6 months)
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    current_month = date.today().month
    monthly_trend = []
    
    for i in range(5, -1, -1):
        month_num = (current_month - i - 1) % 12 + 1
        month_year = year if month_num <= current_month else year - 1
        
        month_total = LeaveRequest.query.filter(
            db.extract('month', LeaveRequest.created_at) == month_num,
            db.extract('year', LeaveRequest.created_at) == month_year
        ).count()
        
        month_approved = LeaveRequest.query.filter(
            db.extract('month', LeaveRequest.created_at) == month_num,
            db.extract('year', LeaveRequest.created_at) == month_year,
            LeaveRequest.status == 'approved'
        ).count()
        
        month_rejected = LeaveRequest.query.filter(
            db.extract('month', LeaveRequest.created_at) == month_num,
            db.extract('year', LeaveRequest.created_at) == month_year,
            LeaveRequest.status == 'rejected'
        ).count()
        
        month_days = db.session.query(db.func.sum(LeaveRequest.total_days)).filter(
            db.extract('month', LeaveRequest.created_at) == month_num,
            db.extract('year', LeaveRequest.created_at) == month_year,
            LeaveRequest.status == 'approved'
        ).scalar() or 0
        
        monthly_trend.append({
            'name': months[month_num - 1],
            'total': month_total,
            'approved': month_approved,
            'rejected': month_rejected,
            'days': month_days,
            'percentage': min(month_total * 10, 100)  # Scale for display
        })
    
    # Top leave takers
    top_employees_raw = db.session.query(
        User,
        db.func.sum(LeaveRequest.total_days).label('total')
    ).join(LeaveRequest, User.id == LeaveRequest.user_id).filter(
        LeaveRequest.status == 'approved'
    ).group_by(User.id).order_by(db.desc('total')).limit(5).all()
    
    top_leave_takers = [{
        'name': emp.full_name,
        'initials': emp.initials,
        'department': emp.department or 'Unassigned',
        'days': int(total or 0)
    } for emp, total in top_employees_raw]
    
    # Build stats object
    stats = {
        'total_requests': total_requests,
        'approved': approved,
        'rejected': rejected,
        'total_days': int(total_days),
        'by_type': by_type,
        'by_department': by_department,
        'monthly_trend': monthly_trend,
        'top_leave_takers': top_leave_takers
    }
    
    return render_template('admin/reports.html',
                         stats=stats,
                         departments=Config.DEPARTMENTS,
                         leave_types=Config.LEAVE_TYPES)


# ==================== SETTINGS ====================

@admin_bp.route('/settings')
@login_required
@admin_required
def settings():
    """System settings"""
    return render_template('admin/settings.html',
                         leave_types=Config.LEAVE_TYPES,
                         departments=Config.DEPARTMENTS)


@admin_bp.route('/activity-log')
@login_required
@admin_required
def activity_log():
    """View activity log"""
    page = request.args.get('page', 1, type=int)
    action_filter = request.args.get('action', '')
    from_date = request.args.get('from_date', '')
    to_date = request.args.get('to_date', '')
    
    query = ActivityLog.query
    
    if action_filter:
        query = query.filter(ActivityLog.action.ilike(f'%{action_filter}%'))
    if from_date:
        query = query.filter(ActivityLog.created_at >= from_date)
    if to_date:
        query = query.filter(ActivityLog.created_at <= to_date + ' 23:59:59')
    
    pagination = query.order_by(ActivityLog.created_at.desc())\
        .paginate(page=page, per_page=50, error_out=False)
    
    return render_template('admin/activity_log.html', 
                         activities=pagination.items,
                         page=page,
                         total_pages=pagination.pages)


# ==================== HELPER FUNCTIONS ====================

def notify_employee(user_id, leave_request, status, remarks=''):
    """Send notification to employee about leave status"""
    status_text = 'approved' if status == 'approved' else 'rejected'
    
    message = f'Your leave request ({leave_request.request_id}) has been {status_text}.'
    if remarks:
        message += f' Remarks: {remarks}'
    
    notification = Notification(
        user_id=user_id,
        title=f'Leave Request {status_text.title()}',
        message=message,
        type='success' if status == 'approved' else 'danger',
        link=url_for('employee.view_leave', leave_id=leave_request.id)
    )
    db.session.add(notification)
    db.session.commit()


def log_activity(user_id, action, description):
    """Log activity"""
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
        pass
