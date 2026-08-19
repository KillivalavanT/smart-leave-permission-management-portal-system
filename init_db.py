"""
TechCorp Leave Management System
Database Initialization Script
Creates tables and adds sample data
"""

import os
import sys
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

# Add the project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import User, LeaveRequest, LeaveBalance, Notification, ActivityLog
from config import Config

def init_database():
    """Initialize database with tables and sample data"""
    
    with app.app_context():
        print("🚀 LPM Portal - Leave Management System - Database Setup")
        print("=" * 50)
        
        # Create all tables
        print("\n📦 Creating database tables...")
        db.create_all()
        print("✅ Tables created successfully!")
        
        # Check if admin exists
        admin = User.query.filter_by(role='manager').first()
        
        if admin:
            print(f"\n⚠️ Admin already exists: {admin.email}")
            response = input("Do you want to add sample data anyway? (y/n): ")
            if response.lower() != 'y':
                print("\n✅ Setup complete!")
                return
        
        # Create sample managers
        print("\n👔 Creating sample managers...")
        
        managers_data = [
            {
                'first_name': 'Admin',
                'last_name': 'User',
                'email': 'admin@gmail.com',
                'password': 'admin@123',
                'department': 'Human Resources',
                'designation': 'HR Manager',
                'phone': '+91 98765 43210'
            },
            {
                'first_name': 'Priya',
                'last_name': 'Sharma',
                'email': 'priya.sharma@lpmportal.com',
                'password': 'Manager@123',
                'department': 'Engineering',
                'designation': 'Engineering Manager',
                'phone': '+91 98765 43211'
            }
        ]
        
        created_managers = []
        mgr_count = User.query.filter_by(role='manager').count()
        
        for data in managers_data:
            existing = User.query.filter_by(email=data['email']).first()
            if not existing:
                mgr_count += 1
                manager = User(
                    employee_id=f"MGR{mgr_count:04d}",
                    first_name=data['first_name'],
                    last_name=data['last_name'],
                    email=data['email'],
                    password_hash=generate_password_hash(data['password']),
                    role='manager',
                    is_admin=True,
                    department=data['department'],
                    designation=data['designation'],
                    phone=data['phone'],
                    is_active=True
                )
                db.session.add(manager)
                db.session.commit()
                created_managers.append(manager)
                print(f"   ✅ Created manager: {manager.full_name} ({manager.email})")
        
        # Create sample employees
        print("\n👥 Creating sample employees...")
        
        employees_data = [
            {
                'first_name': 'User',
                'last_name': 'Test',
                'email': 'user@gmail.com',
                'password': 'user@123',
                'department': 'Engineering',
                'designation': 'Software Developer',
                'phone': '+91 98765 43220'
            },
            {
                'first_name': 'Sneha',
                'last_name': 'Reddy',
                'email': 'sneha.reddy@lpmportal.com',
                'password': 'Employee@123',
                'department': 'Engineering',
                'designation': 'Senior Developer',
                'phone': '+91 98765 43221'
            },
            {
                'first_name': 'Vikram',
                'last_name': 'Singh',
                'email': 'vikram.singh@lpmportal.com',
                'password': 'Employee@123',
                'department': 'Marketing',
                'designation': 'Marketing Executive',
                'phone': '+91 98765 43222'
            },
            {
                'first_name': 'Meera',
                'last_name': 'Nair',
                'email': 'meera.nair@lpmportal.com',
                'password': 'Employee@123',
                'department': 'Finance',
                'designation': 'Accountant',
                'phone': '+91 98765 43223'
            },
            {
                'first_name': 'Karthik',
                'last_name': 'Iyer',
                'email': 'karthik.iyer@lpmportal.com',
                'password': 'Employee@123',
                'department': 'Engineering',
                'designation': 'QA Engineer',
                'phone': '+91 98765 43224'
            }
        ]
        
        # Get engineering manager for assignment
        eng_manager = User.query.filter_by(email='priya.sharma@lpmportal.com').first()
        hr_manager = User.query.filter_by(email='admin@gmail.com').first()
        
        created_employees = []
        emp_count = User.query.filter_by(role='employee').count()
        
        for data in employees_data:
            existing = User.query.filter_by(email=data['email']).first()
            if not existing:
                # Assign manager based on department
                manager_id = None
                if data['department'] == 'Engineering' and eng_manager:
                    manager_id = eng_manager.id
                elif hr_manager:
                    manager_id = hr_manager.id
                
                emp_count += 1
                employee = User(
                    employee_id=f"EMP{emp_count:04d}",
                    first_name=data['first_name'],
                    last_name=data['last_name'],
                    email=data['email'],
                    password_hash=generate_password_hash(data['password']),
                    role='employee',
                    is_admin=False,
                    department=data['department'],
                    designation=data['designation'],
                    phone=data['phone'],
                    manager_id=manager_id,
                    is_active=True
                )
                db.session.add(employee)
                db.session.commit()
                created_employees.append(employee)
                print(f"   ✅ Created employee: {employee.full_name} ({employee.email})")
                
                # Create leave balances for employee
                for leave_type, leave_info in Config.LEAVE_TYPES.items():
                    # Handle both formats - dict with annual_quota or just integer
                    if isinstance(leave_info, dict):
                        days = leave_info.get('annual_quota', 12)
                    else:
                        days = leave_info
                    
                    balance = LeaveBalance(
                        user_id=employee.id,
                        leave_type=leave_type,
                        total_days=days,
                        used_days=0,
                        year=datetime.now().year
                    )
                    db.session.add(balance)
                db.session.commit()
        
        # Create sample leave requests
        print("\n📝 Creating sample leave requests...")
        
        if created_employees:
            leave_requests_data = [
                {
                    'user': created_employees[0],
                    'leave_type': 'sick',
                    'start_date': datetime.now() + timedelta(days=5),
                    'end_date': datetime.now() + timedelta(days=6),
                    'reason': 'Not feeling well, need rest',
                    'status': 'pending'
                },
                {
                    'user': created_employees[1],
                    'leave_type': 'casual',
                    'start_date': datetime.now() + timedelta(days=10),
                    'end_date': datetime.now() + timedelta(days=12),
                    'reason': 'Family function',
                    'status': 'approved'
                },
                {
                    'user': created_employees[2],
                    'leave_type': 'earned',
                    'start_date': datetime.now() + timedelta(days=20),
                    'end_date': datetime.now() + timedelta(days=25),
                    'reason': 'Annual vacation',
                    'status': 'pending'
                }
            ]
            
            req_count = LeaveRequest.query.count()
            for data in leave_requests_data:
                req_count += 1
                # Calculate total days
                total_days = (data['end_date'].date() - data['start_date'].date()).days + 1
                
                request = LeaveRequest(
                    request_id=f"LR-{datetime.now().year}-{req_count:04d}",
                    user_id=data['user'].id,
                    leave_type=data['leave_type'],
                    start_date=data['start_date'],
                    end_date=data['end_date'],
                    total_days=total_days,
                    reason=data['reason'],
                    status=data['status']
                )
                db.session.add(request)
                db.session.commit()
                print(f"   ✅ Created leave request: {data['user'].full_name} - {data['leave_type']} leave")
        
        # Create sample notifications
        print("\n🔔 Creating sample notifications...")
        
        if created_employees and created_managers:
            notifications = [
                Notification(
                    user_id=created_managers[0].id,
                    title='New Leave Request',
                    message='Arun Patel has applied for sick leave',
                    type='leave_request'
                ),
                Notification(
                    user_id=created_employees[0].id,
                    title='Welcome to LPM Portal',
                    message='Your account has been created successfully. You can now apply for leaves.',
                    type='system'
                )
            ]
            
            for notif in notifications:
                db.session.add(notif)
            db.session.commit()
            print("   ✅ Sample notifications created")
        
        # Print summary
        print("\n" + "=" * 50)
        print("🎉 DATABASE SETUP COMPLETE!")
        print("=" * 50)
        print("\n📋 Sample Login Credentials:")
        print("-" * 50)
        print("\n🔐 ADMIN/MANAGER LOGIN:")
        print("   URL: http://localhost:5000/admin/login")
        print("   Email: admin@gmail.com")
        print("   Password: admin@123")
        print("\n👤 EMPLOYEE LOGIN:")
        print("   URL: http://localhost:5000/login")
        print("   Email: user@gmail.com")
        print("   Password: user@123")
        print("\n🔑 FIRST-TIME ADMIN SETUP:")
        print("   URL: http://localhost:5000/admin/setup")
        print(f"   Secret Code: {Config.ADMIN_SECRET_CODE}")
        print("\n" + "=" * 50)
        print("Run 'python app.py' to start the server")
        print("=" * 50)

if __name__ == '__main__':
    init_database()
