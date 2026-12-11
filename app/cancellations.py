from datetime import date
from flask import Blueprint, flash, redirect, session, url_for
from app.auth import login_required
from app.db import get_db

cancellations_bp = Blueprint("cancellations", __name__)


@cancellations_bp.post("/leaves/<int:request_id>/cancel")
@login_required
def cancel_leave(request_id):
    db = get_db()
    row = db.execute(
        "SELECT id, start_date, status FROM leave_requests WHERE id=? AND employee_id=?",
        (request_id, session["employee_id"]),
    ).fetchone()
    if row is None:
        flash("Leave request was not found.", "error")
    elif row["status"] != "pending":
        flash("Only pending leave requests can be cancelled.", "warning")
    elif date.fromisoformat(row["start_date"]) <= date.today():
        flash("A leave request that has already started cannot be cancelled here.", "warning")
    else:
        cursor = db.execute("UPDATE leave_requests SET status='cancelled' WHERE id=? AND employee_id=? AND status='pending'", (request_id, session["employee_id"]))
        if cursor.rowcount == 1:
            from app.audit import record_event
            record_event(db, session['employee_id'], 'leave_request_cancelled', 'leave_request', request_id, 'Cancelled by employee')
            db.commit()
            flash("Your pending leave request has been cancelled.", "success")
        else:
            db.rollback()
            flash("This request is no longer pending.", "warning")
    return redirect(url_for("leaves.list_requests"))
