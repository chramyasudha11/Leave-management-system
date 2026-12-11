from datetime import date
from flask import Blueprint, render_template, session
from app.auth import role_required
from app.db import get_db

manager_dashboard_bp = Blueprint("manager_dashboard", __name__, url_prefix="/manager")


def _team_scope(db):
    if session.get("role") == "admin":
        return "", []
    employee_id = session["employee_id"]
    return (
        " AND lr.employee_id IN ("
        "SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id "
        "WHERE t.manager_id=? OR t.manager_id IN ("
        "SELECT manager_id FROM approval_delegations "
        "WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on))",
        [employee_id, employee_id],
    )


@manager_dashboard_bp.get("/dashboard")
@role_required("manager", "admin")
def dashboard():
    db = get_db()
    scope, scope_params = _team_scope(db)
    counts = db.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN lr.status='pending' THEN 1 ELSE 0 END) AS pending, "
        "SUM(CASE WHEN lr.status='approved' THEN 1 ELSE 0 END) AS approved, "
        "SUM(CASE WHEN lr.status='rejected' THEN 1 ELSE 0 END) AS rejected, "
        "SUM(CASE WHEN lr.status='pending' AND julianday('now')-julianday(lr.created_at)>3 THEN 1 ELSE 0 END) AS overdue "
        "FROM leave_requests lr WHERE 1=1" + scope, scope_params
    ).fetchone()
    pending = db.execute(
        "SELECT lr.id, lr.start_date, lr.end_date, lr.total_days, lr.reason, lr.created_at, "
        "CAST(julianday('now')-julianday(lr.created_at) AS INTEGER) AS waiting_days, "
        "e.full_name AS employee_name, lt.name AS leave_type "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE lr.status='pending'" + scope +
        " ORDER BY lr.created_at ASC, lr.id ASC LIMIT 8", scope_params
    ).fetchall()
    upcoming = db.execute(
        "SELECT lr.start_date, lr.end_date, lr.total_days, e.full_name AS employee_name, "
        "lt.name AS leave_type FROM leave_requests lr "
        "JOIN employees e ON e.id=lr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE lr.status='approved' AND lr.end_date>=date('now') "
        "AND lr.start_date<=date('now','+30 day')" + scope +
        " ORDER BY lr.start_date, e.full_name LIMIT 12", scope_params
    ).fetchall()
    return render_template(
        "dashboard/manager.html", counts=counts, pending=pending,
        upcoming=upcoming, today=date.today().isoformat(),
    )
