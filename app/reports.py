import csv
import io
from flask import Blueprint, make_response, render_template, request, session
from app.auth import role_required
from app.db import get_db

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")
VALID_STATUSES = {"pending", "approved", "rejected", "cancelled"}


def filtered_requests():
    status = request.args.get("status", "").strip().lower()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    employee = request.args.get("employee", "").strip()
    clauses = []
    params = []
    if session.get("role") != "admin":
        clauses.append("lr.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=?)")
        params.append(session["employee_id"])
    if status in VALID_STATUSES:
        clauses.append("lr.status=?")
        params.append(status)
    if start_date:
        clauses.append("lr.start_date>=?")
        params.append(start_date)
    if end_date:
        clauses.append("lr.end_date<=?")
        params.append(end_date)
    if employee:
        clauses.append("e.full_name LIKE ?")
        params.append("%" + employee + "%")
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return get_db().execute(
        "SELECT lr.id, e.full_name AS employee_name, e.email, lt.name AS leave_type, "
        "lr.start_date, lr.end_date, lr.total_days, lr.status, lr.reason, "
        "lr.manager_comment, lr.created_at "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id" + where +
        " ORDER BY lr.created_at DESC", params
    ).fetchall()


@reports_bp.get("/")
@role_required("manager", "admin")
def report_page():
    return render_template("reports/index.html", requests=filtered_requests())


@reports_bp.get("/leave-requests.csv")
@role_required("manager", "admin")
def export_leave_requests():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Request ID", "Employee", "Email", "Leave type", "Start date", "End date", "Days", "Status", "Reason", "Manager comment", "Submitted at"])
    def safe_csv_cell(value):
        text = str(value if value is not None else "")
        if text.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            return "'" + text
        return text
    for row in filtered_requests():
        writer.writerow([row["id"], safe_csv_cell(row["employee_name"]), safe_csv_cell(row["email"]), safe_csv_cell(row["leave_type"]), row["start_date"], row["end_date"], row["total_days"], safe_csv_cell(row["status"]), safe_csv_cell(row["reason"]), safe_csv_cell(row["manager_comment"]), row["created_at"]])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=leave-requests.csv"
    return response
