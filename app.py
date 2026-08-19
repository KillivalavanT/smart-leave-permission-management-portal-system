"""
Leave Management System - Main Application
Enterprise Edition
"""
from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager, current_user
from config import Config
from models import db, User

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Context processor for global template variables
@app.context_processor
def inject_globals():
    from datetime import datetime
    return {
        'company_name': Config.COMPANY_NAME,
        'company_short': Config.COMPANY_SHORT,
        'leave_types': Config.LEAVE_TYPES,
        'departments': Config.DEPARTMENTS,
        'now': datetime.now
    }

# Template filters
@app.template_filter('dateformat')
def dateformat(value, format='%d %b %Y'):
    if value is None:
        return ''
    return value.strftime(format)

@app.template_filter('timeago')
def timeago(value):
    if value is None:
        return ''
    from datetime import datetime
    now = datetime.utcnow()
    diff = now - value
    
    if diff.days > 30:
        return value.strftime('%d %b %Y')
    elif diff.days > 0:
        return f"{diff.days} day{'s' if diff.days > 1 else ''} ago"
    elif diff.seconds > 3600:
        hours = diff.seconds // 3600
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    elif diff.seconds > 60:
        minutes = diff.seconds // 60
        return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
    else:
        return "Just now"

# Register blueprints
from routes.auth import auth_bp
from routes.employee import employee_bp
from routes.admin import admin_bp
from routes.api import api_bp

app.register_blueprint(auth_bp)
app.register_blueprint(employee_bp, url_prefix='/employee')
app.register_blueprint(admin_bp, url_prefix='/admin')
app.register_blueprint(api_bp, url_prefix='/api')

# Root route
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_manager():
            return redirect(url_for('admin.dashboard'))
        return redirect(url_for('employee.dashboard'))
    return redirect(url_for('auth.login'))

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('errors/500.html'), 500

@app.errorhandler(403)
def forbidden_error(error):
    return render_template('errors/403.html'), 403

# Create tables on first request
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
