from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from app.auth import login_required
from app.db import get_db

approvals_bp=Blueprint("approvals",__name__)


def can_review_employee(db, employee_id):
    if session.get("role")=="admin":
        return True
    return db.execute(
        "SELECT 1 FROM team_members tm JOIN teams t ON t.id=tm.team_id "
        "WHERE tm.employee_id=? AND (t.manager_id=? OR t.manager_id IN "
        "(SELECT manager_id FROM approval_delegations WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on)) LIMIT 1",
        (employee_id,session["employee_id"],session["employee_id"])
    ).fetchone() is not None


@approvals_bp.get("/approvals")
@login_required
def approval_queue():
    db=get_db()
    if session.get("role")=="admin":
        rows=db.execute("SELECT lr.*,e.full_name AS employee_name,e.email,lt.name AS leave_type FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id WHERE lr.status='pending' ORDER BY lr.created_at ASC").fetchall()
    else:
        active=db.execute("SELECT 1 FROM teams WHERE manager_id=? UNION SELECT 1 FROM approval_delegations WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on LIMIT 1",(session["employee_id"],session["employee_id"])).fetchone()
        if not active:
            flash("You do not have an active team approval assignment.","error")
            return redirect(url_for("dashboard.employee_dashboard"))
        rows=db.execute(
            "SELECT lr.*,e.full_name AS employee_name,e.email,lt.name AS leave_type FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id "
            "WHERE lr.status='pending' AND lr.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=? OR t.manager_id IN (SELECT manager_id FROM approval_delegations WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on)) ORDER BY lr.created_at ASC",
            (session["employee_id"],session["employee_id"])
        ).fetchall()
    return render_template("approvals/queue.html",requests=rows)


@approvals_bp.post("/approvals/<int:request_id>")
@login_required
def review_request(request_id):
    decision=request.form.get("decision","").strip().lower()
    comment=request.form.get("manager_comment","").strip()
    if decision not in ("approved","rejected"):
        abort(400)
    if decision == "rejected" and not comment:
        flash("Add a comment explaining why this request is being rejected.","error")
        return redirect(url_for("approvals.approval_queue"))
    db=get_db()
    owner=db.execute("SELECT employee_id FROM leave_requests WHERE id=? AND status='pending'",(request_id,)).fetchone()
    if owner and not can_review_employee(db,owner["employee_id"]):
        flash("You are not assigned to review this employee's requests.","error")
        return redirect(url_for("approvals.approval_queue"))
    if not owner:
        flash("This request is no longer pending or does not exist.","warning")
        return redirect(url_for("approvals.approval_queue"))
    cursor=db.execute("UPDATE leave_requests SET status=?,manager_comment=?,reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",(decision,comment,session["employee_id"],request_id))
    if cursor.rowcount:
        from app.audit import record_event
        from app.notifications import add_notification
        record_event(db,session["employee_id"],"leave_request_"+decision,"leave_request",request_id,comment)
        add_notification(db,owner["employee_id"],"Leave request "+decision,"Your leave request has been "+decision+".","/leaves")
        db.commit()
        flash("Leave request "+decision+".","success")
    else:
        db.rollback()
        flash("This request is no longer pending.","warning")
    return redirect(url_for("approvals.approval_queue"))
