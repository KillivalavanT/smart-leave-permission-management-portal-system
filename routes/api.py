"""
API Routes - AJAX endpoints for dynamic functionality
"""
from flask import Blueprint, request, jsonify, send_file
from flask_login import login_required, current_user
from models import db, LeaveRequest, Notification
from ai_generator import generate_leave_letter
from config import Config
from datetime import datetime
import io

api_bp = Blueprint('api', __name__)


@api_bp.route('/generate-letter', methods=['POST'])
@login_required
def generate_letter():
    """Generate AI leave letter"""
    data = request.get_json()
    
    leave_type = data.get('leave_type', '')
    start_date = data.get('start_date', '')
    end_date = data.get('end_date', '')
    reason = data.get('reason', '')
    
    if not all([leave_type, start_date, end_date, reason]):
        return jsonify({'error': 'All fields are required'}), 400
    
    try:
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        total_days = (end - start).days + 1
    except ValueError:
        return jsonify({'error': 'Invalid date format'}), 400
    
    # Get leave type name
    leave_type_info = Config.LEAVE_TYPES.get(leave_type, {})
    leave_type_name = leave_type_info.get('name', leave_type.title())
    
    # Generate letter
    letter = generate_leave_letter(
        employee_name=current_user.full_name,
        employee_id=current_user.employee_id,
        department=current_user.department,
        leave_type=leave_type_name,
        start_date=start,
        end_date=end,
        total_days=total_days,
        reason=reason
    )
    
    return jsonify({'letter': letter})


@api_bp.route('/download-letter/<int:leave_id>')
@login_required
def download_letter(leave_id):
    """Download leave letter as PDF"""
    leave = LeaveRequest.query.get_or_404(leave_id)
    
    # Check permission
    if leave.user_id != current_user.id and not current_user.is_manager():
        return jsonify({'error': 'Access denied'}), 403
    
    if not leave.generated_letter:
        return jsonify({'error': 'No letter available'}), 404
    
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.enums import TA_JUSTIFY
        
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4,
                              rightMargin=inch, leftMargin=inch,
                              topMargin=inch, bottomMargin=inch)
        
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            name='Justify',
            alignment=TA_JUSTIFY,
            fontSize=12,
            leading=18
        ))
        
        story = []
        
        # Title
        title_style = ParagraphStyle(
            name='Title',
            fontSize=16,
            alignment=1,
            spaceAfter=20
        )
        story.append(Paragraph("Leave Application", title_style))
        story.append(Spacer(1, 0.5*inch))
        
        # Letter content
        for line in leave.generated_letter.split('\n'):
            if line.strip():
                story.append(Paragraph(line, styles['Justify']))
            else:
                story.append(Spacer(1, 0.2*inch))
        
        # Status stamp
        if leave.status == 'approved':
            stamp = ParagraphStyle(
                name='Stamp',
                fontSize=14,
                alignment=1,
                textColor='green',
                spaceBefore=30
            )
            story.append(Spacer(1, 0.5*inch))
            story.append(Paragraph(f"✓ APPROVED on {leave.approval_date.strftime('%d %B %Y')}", stamp))
            if leave.approver:
                story.append(Paragraph(f"By: {leave.approver.full_name}", styles['Normal']))
        
        doc.build(story)
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f'leave_letter_{leave.request_id}.pdf',
            mimetype='application/pdf'
        )
        
    except ImportError:
        # Fallback to text file if reportlab not installed
        return leave.generated_letter, 200, {
            'Content-Type': 'text/plain',
            'Content-Disposition': f'attachment; filename=leave_letter_{leave.request_id}.txt'
        }


@api_bp.route('/notifications')
@login_required
def get_notifications():
    """Get user notifications"""
    notifications = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc()).limit(10).all()
    
    return jsonify({
        'notifications': [{
            'id': n.id,
            'title': n.title,
            'message': n.message,
            'type': n.type,
            'link': n.link,
            'is_read': n.is_read,
            'created_at': n.created_at.isoformat()
        } for n in notifications],
        'unread_count': current_user.get_unread_notifications_count()
    })


@api_bp.route('/leave-balance')
@login_required
def get_leave_balance():
    """Get user's leave balance"""
    balances = current_user.get_all_balances()
    
    return jsonify({
        'balances': [{
            'type': b.leave_type,
            'type_name': Config.LEAVE_TYPES.get(b.leave_type, {}).get('name', b.leave_type),
            'total': b.total_days,
            'used': b.used_days,
            'available': b.available_days
        } for b in balances]
    })


@api_bp.route('/dashboard-stats')
@login_required
def dashboard_stats():
    """Get dashboard statistics"""
    if current_user.is_manager():
        # Admin stats
        from models import User
        from datetime import date
        
        pending = LeaveRequest.query.filter_by(status='pending').count()
        today_leave = LeaveRequest.query.filter(
            LeaveRequest.status == 'approved',
            LeaveRequest.start_date <= date.today(),
            LeaveRequest.end_date >= date.today()
        ).count()
        total_employees = User.query.filter_by(role='employee', is_active=True).count()
        
        return jsonify({
            'pending_requests': pending,
            'today_on_leave': today_leave,
            'total_employees': total_employees
        })
    else:
        # Employee stats
        pending = LeaveRequest.query.filter_by(
            user_id=current_user.id, status='pending'
        ).count()
        approved = LeaveRequest.query.filter_by(
            user_id=current_user.id, status='approved'
        ).count()
        
        return jsonify({
            'pending_requests': pending,
            'approved_leaves': approved
        })
