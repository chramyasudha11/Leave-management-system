from flask import Blueprint, abort, render_template, session
from app.auth import login_required
from app.db import get_db

history_bp=Blueprint("leave_history",__name__,url_prefix="/leaves")


@history_bp.get("/<int:request_id>/history")
@login_required
def request_history(request_id):
    row=get_db().execute(
        "SELECT lr.*,lt.name AS leave_type,e.full_name AS reviewer_name "
        "FROM leave_requests lr JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "LEFT JOIN employees e ON e.id=lr.reviewed_by WHERE lr.id=? AND lr.employee_id=?",
        (request_id,session["employee_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return render_template("leaves/history.html",item=row)
