from app.routes.main import main_bp
from app.routes.auth import auth_bp
from app.routes.dashboard import dashboard_bp
from app.routes.assignments import assignments_bp
from app.routes.grades import grades_bp
from app.routes.classes import classes_bp
from app.routes.messages import messages_bp
from app.routes.admin import admin_bp
from app.routes.api import api_bp

__all__ = [
    "main_bp",
    "auth_bp",
    "dashboard_bp",
    "assignments_bp",
    "grades_bp",
    "classes_bp",
    "messages_bp",
    "admin_bp",
    "api_bp",
]
