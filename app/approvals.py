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
    cursor = db.execute(
        "UPDATE leave_requests SET status=?, manager_comment=?, reviewed_by=?, reviewed_at=CURRENT_TIMESTAMP "
        "WHERE id=? AND status='pending'",
        (decision, comment, session["employee_id"], request_id),
    )
    if cursor.rowcount != 1:
        db.rollback()
        flash("This request is no longer pending or does not exist.", "warning")
    else:
        db.commit()
        flash("Leave request " + decision + ".", "success")
    return redirect(url_for("approvals.approval_queue"))
