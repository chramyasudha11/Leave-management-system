from datetime import date
from flask import Blueprint, render_template, session
from app.auth import login_required
from app.db import get_db

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/dashboard")
@login_required
def employee_dashboard():
    db = get_db()
    employee_id = session["employee_id"]
    totals = db.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) AS pending, "
        "SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) AS approved, "
        "SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) AS rejected "
        "FROM leave_requests WHERE employee_id=?", (employee_id,)
    ).fetchone()
    balance_year=date.today().year
    balances = db.execute(
        "SELECT lt.name,lt.annual_days+COALESCE((SELECT SUM(a.adjustment_days) FROM leave_balance_adjustments a WHERE a.employee_id=? AND a.leave_type_id=lt.id AND a.balance_year=?),0) AS annual_days,"
        "COALESCE(SUM(CASE WHEN lr.status='approved' AND substr(lr.start_date,1,4)=? THEN lr.total_days ELSE 0 END),0) AS used_days "
        "FROM leave_types lt LEFT JOIN leave_requests lr ON lr.leave_type_id=lt.id AND lr.employee_id=? "
        "WHERE lt.is_active=1 GROUP BY lt.id ORDER BY lt.name",(employee_id,balance_year,str(balance_year),employee_id)
    ).fetchall()
    recent = db.execute(
        "SELECT lr.*, lt.name AS leave_type FROM leave_requests lr "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE lr.employee_id=? ORDER BY lr.created_at DESC LIMIT 5", (employee_id,)
    ).fetchall()
    return render_template("dashboard/employee.html", totals=totals, balances=balances, recent=recent)
