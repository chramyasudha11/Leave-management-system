from flask import Blueprint, flash, redirect, session, url_for
from app.auth import login_required
from app.db import get_db

withdraw_bp=Blueprint("withdraw",__name__,url_prefix="/leaves")


@withdraw_bp.post("/<int:request_id>/withdraw")
@login_required
def withdraw_pending(request_id):
    db=get_db()
    cursor=db.execute(
        "UPDATE leave_requests SET status='cancelled' WHERE id=? AND employee_id=? AND status='pending'",
        (request_id,session["employee_id"])
    )
    if cursor.rowcount:
        from app.audit import record_event
        record_event(db,session["employee_id"],"leave_request_withdrawn","leave_request",request_id,"Employee withdrew pending request")
        db.commit()
        flash("Pending leave request withdrawn.","success")
    else:
        db.rollback()
        flash("Only your own pending requests can be withdrawn.","error")
    return redirect(url_for("leaves.list_requests"))
