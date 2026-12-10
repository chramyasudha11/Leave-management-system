from flask import Blueprint, abort, flash, redirect, request, session, url_for
from app.auth import role_required
from app.db import get_db

bulk_approvals_bp=Blueprint("bulk_approvals",__name__)


@bulk_approvals_bp.post("/approvals/bulk")
@role_required("manager","admin")
def bulk_review():
    decision=request.form.get("decision","").strip().lower()
    ids={int(value) for value in request.form.getlist("request_ids") if value.isdigit()}
    comment=request.form.get("manager_comment","").strip()
    if decision not in ("approved","rejected") or not ids:
        abort(400)
    if decision=="rejected" and not comment:
        flash("Add a reason before rejecting selected requests.","error")
        return redirect(url_for("approvals.approval_queue"))
    db=get_db()
    changed=0
    for request_id in ids:
        owner=db.execute("SELECT employee_id FROM leave_requests WHERE id=? AND status='pending'",(request_id,)).fetchone()
        if not owner:
            continue
        if session.get("role")!="admin":
            allowed=db.execute("SELECT 1 FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE tm.employee_id=? AND (t.manager_id=? OR t.manager_id IN (SELECT manager_id FROM approval_delegations WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on)) LIMIT 1",(owner["employee_id"],session["employee_id"],session["employee_id"])).fetchone()
            if not allowed:
                continue
        cursor=db.execute("UPDATE leave_requests SET status=?,manager_comment=?,reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",(decision,comment,session["employee_id"],request_id))
        if cursor.rowcount:
            from app.audit import record_event
            from app.notifications import add_notification
            record_event(db,session["employee_id"],"leave_request_"+decision,"leave_request",request_id,comment or "Bulk decision")
            add_notification(db,owner["employee_id"],"Leave request "+decision,"Your leave request has been "+decision+".","/leaves")
            changed+=1
    db.commit()
    flash(str(changed)+" request(s) "+decision+".","success")
    return redirect(url_for("approvals.approval_queue"))
