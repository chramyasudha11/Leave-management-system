from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.approvals import can_review_employee
from app.db import get_db

escalations_bp = Blueprint("escalations", __name__)


@escalations_bp.post("/approvals/<int:request_id>/escalate")
@role_required("manager", "admin")
def escalate_overdue_request(request_id):
    db = get_db()
    item = db.execute(
        "SELECT lr.id,lr.employee_id,lr.created_at,e.full_name AS employee_name "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id "
        "WHERE lr.id=? AND lr.status='pending'",
        (request_id,),
    ).fetchone()
    if item is None:
        flash("Only pending requests can be escalated.", "warning")
        return redirect(url_for("approvals.approval_queue"))
    if not can_review_employee(db, item["employee_id"]):
        abort(403)
    policy = db.execute(
        "SELECT COALESCE(MIN(COALESCE(s.max_wait_days,3)),3) FROM team_members tm "
        "LEFT JOIN team_approval_sla s ON s.team_id=tm.team_id WHERE tm.employee_id=?",
        (item["employee_id"],),
    ).fetchone()[0]
    elapsed = db.execute("SELECT julianday('now')-julianday(?)", (item["created_at"],)).fetchone()[0] or 0
    if elapsed < policy:
        flash("This request can be escalated after " + str(policy) + " days under the team's response target.", "warning")
        return redirect(url_for("approvals.approval_queue"))
    existing = db.execute(
        "SELECT id FROM leave_escalations WHERE leave_request_id=?",
        (request_id,),
    ).fetchone()
    if existing:
        flash("This request has already been escalated to administrators.", "warning")
        return redirect(url_for("approvals.approval_queue"))
    cursor = db.execute(
        "INSERT INTO leave_escalations(leave_request_id,escalated_by) VALUES(?,?)",
        (request_id, session["employee_id"]),
    )
    admins = db.execute(
        "SELECT id FROM employees WHERE role='admin' AND is_active=1"
    ).fetchall()
    from app.notifications import add_notification
    for admin in admins:
        add_notification(
            db, admin["id"], "Overdue leave approval escalated",
            item["employee_name"] + "'s leave request has been escalated for attention.",
            "/admin/leave-escalations",
        )
    from app.audit import record_event
    record_event(
        db, session["employee_id"], "leave_request_escalated",
        "leave_request", request_id, "Escalated after " + str(policy) + " day(s) pending",
    )
    db.commit()
    flash("The overdue request was escalated to administrators.", "success")
    return redirect(url_for("approvals.approval_queue"))


@escalations_bp.get("/admin/leave-escalations")
@role_required("admin")
def escalation_queue():
    rows = get_db().execute(
        "SELECT x.id,x.leave_request_id,x.created_at,x.status,e.full_name AS escalated_by_name,"
        "owner.full_name AS employee_name,lr.start_date,lr.end_date,lr.total_days,lt.name AS leave_type,"
        "lr.reason AS leave_reason "
        "FROM leave_escalations x JOIN leave_requests lr ON lr.id=x.leave_request_id "
        "JOIN employees owner ON owner.id=lr.employee_id "
        "LEFT JOIN employees e ON e.id=x.escalated_by "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE x.status='open' ORDER BY x.created_at ASC,x.id ASC"
    ).fetchall()
    return render_template("admin/escalations.html", escalations=rows)


@escalations_bp.post("/admin/leave-escalations/<int:escalation_id>/resolve")
@role_required("admin")
def resolve_escalation(escalation_id):
    comment = request.form.get("admin_comment", "").strip()
    db = get_db()
    item = db.execute(
        "SELECT x.*,lr.employee_id,lr.status AS leave_status "
        "FROM leave_escalations x JOIN leave_requests lr ON lr.id=x.leave_request_id "
        "WHERE x.id=? AND x.status='open'",
        (escalation_id,),
    ).fetchone()
    if item is None:
        flash("This escalation is already resolved or does not exist.", "warning")
        return redirect(url_for("escalations.escalation_queue"))
    cursor = db.execute(
        "UPDATE leave_escalations SET status='resolved',admin_comment=?,resolved_by=?,"
        "resolved_at=CURRENT_TIMESTAMP WHERE id=? AND status='open'",
        (comment, session["employee_id"], escalation_id),
    )
    if cursor.rowcount:
        from app.audit import record_event
        record_event(
            db, session["employee_id"], "leave_escalation_resolved",
            "leave_request", item["leave_request_id"], comment or "Administrator acknowledged escalation",
        )
        if item["escalated_by"]:
            from app.notifications import add_notification
            add_notification(
                db, item["escalated_by"], "Leave escalation acknowledged",
                "An administrator reviewed your escalation for leave request #" +
                str(item["leave_request_id"]) + ".", "/approvals",
            )
        db.commit()
        flash("Escalation marked as resolved.", "success")
    else:
        db.rollback()
        flash("This escalation has already been resolved.", "warning")
    return redirect(url_for("escalations.escalation_queue"))
