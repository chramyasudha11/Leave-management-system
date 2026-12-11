from datetime import date
import csv
import io
from flask import Blueprint, make_response, render_template, request
from app.auth import role_required
from app.db import get_db

balance_overview_bp = Blueprint("balance_overview", __name__, url_prefix="/admin/balance-overview")


def _balance_report():
    year = request.args.get("year", date.today().year, type=int)
    if year < 2000 or year > 2100:
        year = date.today().year
    employee = request.args.get("employee", "").strip()[:100]
    leave_type_id = request.args.get("leave_type_id", type=int)
    clauses = []
    params = [str(year), str(year), str(year)]
    if employee:
        clauses.append("(full_name LIKE ? OR email LIKE ?)")
        params.extend(["%" + employee + "%", "%" + employee + "%"])
    if leave_type_id:
        clauses.append("leave_type_id=?")
        params.append(leave_type_id)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = (
        "WITH balance_data AS ("
        "SELECT e.id AS employee_id,e.full_name,e.email,lt.id AS leave_type_id,lt.name AS leave_type,"
        "lt.annual_days+COALESCE((SELECT SUM(a.adjustment_days) FROM leave_balance_adjustments a "
        "WHERE a.employee_id=e.id AND a.leave_type_id=lt.id AND a.balance_year=?),0) AS entitlement,"
        "COALESCE((SELECT SUM(l.total_days) FROM leave_requests l WHERE l.employee_id=e.id "
        "AND l.leave_type_id=lt.id AND l.status='approved' AND substr(l.start_date,1,4)=?),0) AS used_days,"
        "COALESCE((SELECT SUM(l.total_days) FROM leave_requests l WHERE l.employee_id=e.id "
        "AND l.leave_type_id=lt.id AND l.status='pending' AND substr(l.start_date,1,4)=?),0) AS pending_days "
        "FROM employees e CROSS JOIN leave_types lt WHERE e.is_active=1 AND lt.is_active=1) "
        "SELECT *,MAX(entitlement-used_days-pending_days,0) AS available_days,"
        "MAX(used_days+pending_days-entitlement,0) AS overdrawn_days FROM balance_data"
        + where + " ORDER BY full_name,leave_type"
    )
    return year, employee, leave_type_id, get_db().execute(sql, params).fetchall()


@balance_overview_bp.get("/")
@role_required("admin")
def overview():
    year, employee, leave_type_id, rows = _balance_report()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = 25
    pages = max(1, (len(rows) + per_page - 1) // per_page)
    page = min(page, pages)
    leave_types = get_db().execute(
        "SELECT id,name FROM leave_types WHERE is_active=1 ORDER BY name"
    ).fetchall()
    return render_template(
        "admin/balance_overview.html", rows=rows[(page-1)*per_page:page*per_page],
        total=len(rows), page=page, pages=pages, year=year, employee=employee,
        leave_type_id=leave_type_id, leave_types=leave_types,
    )


@balance_overview_bp.get("/export.csv")
@role_required("admin")
def export_overview():
    year, employee, leave_type_id, rows = _balance_report()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Employee", "Email", "Leave type", "Year", "Entitlement", "Approved days", "Pending days", "Available days", "Overdrawn days"])
    def safe_cell(value):
        text = str(value if value is not None else "")
        if text.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            return "'" + text
        return text
    for row in rows:
        writer.writerow([
            safe_cell(row["full_name"]), safe_cell(row["email"]), safe_cell(row["leave_type"]),
            year, row["entitlement"], row["used_days"], row["pending_days"],
            row["available_days"], row["overdrawn_days"],
        ])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=employee-leave-balance-overview.csv"
    return response
