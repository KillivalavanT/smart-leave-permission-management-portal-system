# Smart Leave Permission Portal

A web-based Leave Management System built with Python, Flask, and SQLite.

## Features
* **Role-Based Access**: Separate logic and views for Admins and Employees.
* **Authentication**: Secure login/register system using Flask-Login.
* **Leave Management**: Employees can apply for leave and view balance/history. Admins can approve/reject leaves.
* **Reports**: Generate PDF reports for leave activities.

## Tech Stack
* **Backend**: Python, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF
* **Database**: SQLite
* **Frontend**: HTML, CSS, JavaScript, Jinja2 Templates
* **Reporting**: ReportLab

## Setup Instructions

1. **Clone the repository**
2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   ```
3. **Activate the virtual environment**:
   * Windows: `venv\Scripts\activate` 
   * Mac/Linux: `source venv/bin/activate`
4. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
5. **Initialize Database** (if applicable):
   ```bash
   python init_db.py
   ```
6. **Run the application**:
   ```bash
   python app.py
   ```

## Folder Structure
* `app.py`: Main application entry point.
* `config.py`: Application configurations.
* `models.py`: Database models definition.
* `routes/`: Contains controllers/views for auth, admin, and employee flows.
* `templates/`: HTML templates grouped by roles.
* `static/`: CSS, JS, and user-uploaded files.