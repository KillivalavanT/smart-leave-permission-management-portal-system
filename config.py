"""
Configuration settings for Leave Management System
Enterprise Edition - LPM Portal
"""
import os

class Config:
    # Secret key for session management
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'lms-enterprise-secret-key-2026-xK9mP2nQ'
    
    # Database configuration
    BASEDIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASEDIR, 'leave_management.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Upload folder for documents
    UPLOAD_FOLDER = os.path.join(BASEDIR, 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    
    # Company Settings
    COMPANY_NAME = "LPM Portal"
    COMPANY_SHORT = "LPM Portal"
    COMPANY_LOGO = "/static/img/logo.png"
    
    # Role Configuration (Simple: Employee & Admin/Manager)
    ROLES = {
        'employee': {
            'name': 'Employee',
            'level': 1,
            'can_apply_leave': True,
            'can_approve': False,
            'is_admin': False
        },
        'manager': {
            'name': 'Manager',
            'level': 2,
            'can_apply_leave': True,
            'can_approve': True,
            'is_admin': True
        }
    }
    
    # Leave Types with Annual Quota
    LEAVE_TYPES = {
        'sick': {
            'name': 'Sick Leave',
            'icon': 'bi-thermometer-half',
            'color': 'danger',
            'annual_quota': 12,
            'description': 'For health-related absences'
        },
        'casual': {
            'name': 'Casual Leave',
            'icon': 'bi-calendar-event',
            'color': 'primary',
            'annual_quota': 12,
            'description': 'For personal matters'
        },
        'earned': {
            'name': 'Earned Leave',
            'icon': 'bi-award',
            'color': 'success',
            'annual_quota': 15,
            'description': 'Privilege/Vacation leave'
        },
        'emergency': {
            'name': 'Emergency Leave',
            'icon': 'bi-exclamation-triangle',
            'color': 'warning',
            'annual_quota': 5,
            'description': 'For urgent situations'
        },
        'wfh': {
            'name': 'Work From Home',
            'icon': 'bi-house-door',
            'color': 'info',
            'annual_quota': 24,
            'description': 'Remote work request'
        },
        'comp_off': {
            'name': 'Compensatory Off',
            'icon': 'bi-clock-history',
            'color': 'secondary',
            'annual_quota': 10,
            'description': 'For extra hours worked'
        }
    }
    
    # Leave Status
    LEAVE_STATUS = {
        'pending': {'name': 'Pending', 'color': 'warning', 'icon': 'bi-hourglass-split'},
        'approved': {'name': 'Approved', 'color': 'success', 'icon': 'bi-check-circle'},
        'rejected': {'name': 'Rejected', 'color': 'danger', 'icon': 'bi-x-circle'},
        'cancelled': {'name': 'Cancelled', 'color': 'secondary', 'icon': 'bi-slash-circle'}
    }
    
    # Departments
    DEPARTMENTS = [
        'Engineering',
        'Product',
        'Design',
        'Marketing',
        'Sales',
        'Human Resources',
        'Finance',
        'Operations',
        'Quality Assurance',
        'Customer Support'
    ]
    
    # Admin Secret Access Code (for first-time admin setup only)
    ADMIN_SECRET_CODE = "LPMPORTAL@ADMIN2026"
