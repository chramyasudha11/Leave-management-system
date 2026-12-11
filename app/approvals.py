from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

approvals_bp = Blueprint("approvals", __name__)


@approvals_bp.get("/approvals")
@role_required("manager", "admin")
def approval_queue():
    rows = get_db().execute(
        "SELECT lr.*, e.full_name AS employee_name, e.email, lt.name AS leave_type "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE lr.status='pending' ORDER BY lr.created_at ASC"
    ).fetchall()
    return render_template("approvals/queue.html", requests=rows)


@approvals_bp.post("/approvals/<int:request_id>")
@role_required("manager", "admin")
def review_request(request_id):
    decision = request.form.get("decision", "").strip().lower()
    comment = request.form.get("manager_comment", "").strip()
    if decision not in ("approved", "rejected"):
        abort(400)
    db = get_db()
    request_owner = db.execute("SELECT employee_id FROM leave_requests WHERE id=? AND status='pending'", (request_id,)).fetchone()
    cursor = db.execute(
        "UPDATE leave_requests SET status=?, manager_comment=?, reviewed_by=?, reviewed_at=CURRENT_TIMESTAMP "
        "WHERE id=? AND status='pending'",
        (decision, comment, session["employee_id"], request_id),
    )
    if cursor.rowcount != 1:
        db.rollback()
        flash("This request is no longer pending or does not exist.", "warning")
    else:
        from app.audit import record_event
        record_event(db, session["employee_id"], "leave_request_" + decision, "leave_request", request_id, comment)
        if request_owner:
            from app.notifications import add_notification
            add_notification(db, request_owner["employee_id"], "Leave request " + decision, "Your leave request has been " + decision + ".", "/leaves")
        db.commit()
        flash("Leave request " + decision + ".", "success")
    return redirect(url_for("approvals.approval_queue"))
