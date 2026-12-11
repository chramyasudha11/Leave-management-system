import csv
import io
from datetime import date
from flask import Blueprint, abort, make_response, render_template, session
from app.auth import login_required
from app.db import get_db
from app.approvals import can_review_employee

history_bp=Blueprint("leave_history",__name__,url_prefix="/leaves")


@history_bp.get("/<int:request_id>/history")
@login_required
def request_history(request_id):
    row=get_db().execute(
        "SELECT lr.*,lt.name AS leave_type,e.full_name AS reviewer_name "
        "FROM leave_requests lr JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "LEFT JOIN employees e ON e.id=lr.reviewed_by WHERE lr.id=?",
        (request_id,)
    ).fetchone()
    if row is None:
        abort(404)
    if row["employee_id"] != session["employee_id"] and not can_review_employee(get_db(), row["employee_id"]):
        abort(404)
    comments=get_db().execute(
        "SELECT c.body,c.created_at,e.full_name AS author_name,c.author_id "
        "FROM leave_request_comments c LEFT JOIN employees e ON e.id=c.author_id "
        "WHERE c.leave_request_id=? ORDER BY c.created_at ASC,c.id ASC",
        (request_id,)
    ).fetchall()
    handover=get_db().execute(
        "SELECT h.*,e.full_name AS backup_name,e.email AS backup_email "
        "FROM leave_request_handovers h JOIN employees e ON e.id=h.backup_employee_id "
        "WHERE h.leave_request_id=?",
        (request_id,)
    ).fetchone()
    backup_candidates=get_db().execute(
        "SELECT DISTINCT e.id,e.full_name,e.email FROM team_members mine "
        "JOIN team_members theirs ON theirs.team_id=mine.team_id "
        "JOIN employees e ON e.id=theirs.employee_id "
        "WHERE mine.employee_id=? AND e.id<>? AND e.is_active=1 ORDER BY e.full_name",
        (row["employee_id"],row["employee_id"])
    ).fetchall()
    attachments=get_db().execute(
        "SELECT id,original_name,content_type,file_size,created_at,uploaded_by FROM leave_request_attachments "
        "WHERE leave_request_id=? ORDER BY created_at ASC,id ASC",
        (request_id,)
    ).fetchall()
    events=get_db().execute(
        "SELECT a.action,a.details,a.created_at,e.full_name AS actor_name "
        "FROM audit_logs a LEFT JOIN employees e ON e.id=a.actor_id "
        "WHERE a.entity_type='leave_request' AND a.entity_id=? "
        "ORDER BY a.created_at ASC,a.id ASC",
        (request_id,)
    ).fetchall()
    return render_template("leaves/history.html",item=row,events=events,comments=comments,attachments=attachments,handover=handover,backup_candidates=backup_candidates,current_date=date.today().isoformat())


@history_bp.get("/my-history.csv")
@login_required
def export_my_leave_history():
    rows=get_db().execute(
        "SELECT lr.id,lt.name AS leave_type,lr.start_date,lr.end_date,lr.total_days,"
        "lr.status,lr.reason,lr.manager_comment,lr.created_at,lr.reviewed_at,"
        "reviewer.full_name AS reviewer_name "
        "FROM leave_requests lr JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "LEFT JOIN employees reviewer ON reviewer.id=lr.reviewed_by "
        "WHERE lr.employee_id=? ORDER BY lr.created_at DESC,lr.id DESC",
        (session["employee_id"],)
    ).fetchall()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["Request ID","Leave type","Start date","End date","Working days","Status","Reason","Reviewer comment","Submitted at","Reviewed at","Reviewed by"])
    def safe_csv_cell(value):
        text = str(value if value is not None else "")
        if text.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            return "'" + text
        return text
    for row in rows:
        writer.writerow([row["id"],safe_csv_cell(row["leave_type"]),row["start_date"],row["end_date"],row["total_days"],safe_csv_cell(row["status"]),safe_csv_cell(row["reason"]),safe_csv_cell(row["manager_comment"]),row["created_at"],row["reviewed_at"],safe_csv_cell(row["reviewer_name"])])
    response=make_response(output.getvalue())
    response.headers["Content-Type"]="text/csv; charset=utf-8"
    response.headers["Content-Disposition"]="attachment; filename=my-leave-history.csv"
    return response
