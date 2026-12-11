from flask import Blueprint, abort, flash, redirect, request, session, url_for

from app.auth import login_required
from app.approvals import can_review_employee
from app.db import get_db

leave_comments_bp = Blueprint("leave_comments", __name__)


@leave_comments_bp.post("/leaves/<int:request_id>/comments")
@login_required
def add_leave_comment(request_id):
    db = get_db()
    leave = db.execute(
        "SELECT employee_id FROM leave_requests WHERE id=?", (request_id,)
    ).fetchone()
    if leave is None:
        abort(404)
    is_owner = leave["employee_id"] == session["employee_id"]
    if not is_owner and not can_review_employee(db, leave["employee_id"]):
        abort(403)
    body = request.form.get("body", "").strip()
    if not body or len(body) > 1000:
        flash("Comments must contain between 1 and 1000 characters.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    cursor = db.execute(
        "INSERT INTO leave_request_comments(leave_request_id,author_id,body) VALUES(?,?,?)",
        (request_id, session["employee_id"], body),
    )
    from app.audit import record_event
    record_event(
        db, session["employee_id"], "leave_request_comment_added",
        "leave_request", request_id, "Comment #" + str(cursor.lastrowid) + " added",
    )
    db.commit()
    flash("Comment added to the leave request.", "success")
    return redirect(url_for("leave_history.request_history", request_id=request_id))
