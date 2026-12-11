from flask import Blueprint, render_template
from app.auth import role_required
from app.db import get_db

manager_dashboard_bp = Blueprint("manager_dashboard", __name__, url_prefix="/manager")


@manager_dashboard_bp.get("/dashboard")
@role_required("manager", "admin")
def dashboard():
    db = get_db()
    counts = db.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending, "
        "SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) AS approved, "
        "SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) AS rejected "
        "FROM leave_requests"
    ).fetchone()
    pending = db.execute(
        "SELECT lr.id, lr.start_date, lr.end_date, lr.total_days, lr.reason, "
        "e.full_name AS employee_name, lt.name AS leave_type "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE lr.status='pending' ORDER BY lr.created_at ASC LIMIT 8"
    ).fetchall()
    return render_template("dashboard/manager.html", counts=counts, pending=pending)
