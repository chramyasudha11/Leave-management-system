from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.auth import login_required
from app.db import get_db

handovers_bp = Blueprint("handovers", __name__)


@handovers_bp.post("/leaves/<int:request_id>/handover")
@login_required
def create_or_update_handover(request_id):
    db = get_db()
    leave = db.execute(
        "SELECT id,employee_id,status,start_date FROM leave_requests WHERE id=?",
        (request_id,),
    ).fetchone()
    if leave is None:
        abort(404)
    if leave["employee_id"] != session["employee_id"]:
        abort(403)
    if leave["status"] not in {"pending", "approved"} or date.fromisoformat(leave["start_date"]) <= date.today():
        flash("A handover can only be arranged for future pending or approved leave.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    backup_id = request.form.get("backup_employee_id", type=int)
    notes = request.form.get("notes", "").strip()
    if not backup_id or len(notes) < 5 or len(notes) > 1000:
        flash("Choose a team colleague and provide handover notes between 5 and 1000 characters.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    backup = db.execute(
        "SELECT e.id,e.full_name FROM employees e WHERE e.id=? AND e.is_active=1 "
        "AND e.id<>? AND EXISTS (SELECT 1 FROM team_members mine "
        "JOIN team_members theirs ON theirs.team_id=mine.team_id "
        "WHERE mine.employee_id=? AND theirs.employee_id=e.id)",
        (backup_id, session["employee_id"], session["employee_id"]),
    ).fetchone()
    if backup is None:
        flash("The selected backup must be an active colleague in one of your teams.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    db.execute(
        "INSERT INTO leave_request_handovers(leave_request_id,employee_id,backup_employee_id,notes,status,response_note,responded_at,created_at,updated_at) "
        "VALUES(?,?,?,?,'pending','',NULL,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP) "
        "ON CONFLICT(leave_request_id) DO UPDATE SET employee_id=excluded.employee_id,"
        "backup_employee_id=excluded.backup_employee_id,notes=excluded.notes,status='pending',"
        "response_note='',responded_at=NULL,updated_at=CURRENT_TIMESTAMP",
        (request_id, session["employee_id"], backup_id, notes),
    )
    from app.notifications import add_notification
    add_notification(
        db, backup_id, "Leave handover requested",
        session.get("full_name", "A colleague") + " asked you to cover their work during upcoming leave.",
        "/my-handovers",
    )
    from app.audit import record_event
    record_event(
        db, session["employee_id"], "leave_handover_requested", "leave_request", request_id,
        "Handover requested from " + backup["full_name"],
    )
    db.commit()
    flash("Handover request sent to " + backup["full_name"] + ".", "success")
    return redirect(url_for("leave_history.request_history", request_id=request_id))


@handovers_bp.get("/my-handovers")
@login_required
def my_handovers():
    rows = get_db().execute(
        "SELECT h.id,h.notes,h.status,h.response_note,h.created_at,h.responded_at,"
        "owner.full_name AS employee_name,lr.id AS leave_request_id,lr.start_date,lr.end_date,"
        "lr.total_days,lt.name AS leave_type "
        "FROM leave_request_handovers h JOIN employees owner ON owner.id=h.employee_id "
        "JOIN leave_requests lr ON lr.id=h.leave_request_id "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id "
        "WHERE h.backup_employee_id=? ORDER BY CASE h.status WHEN 'pending' THEN 0 ELSE 1 END,h.created_at DESC,h.id DESC",
        (session["employee_id"],),
    ).fetchall()
    return render_template("leaves/handovers.html", handovers=rows)


@handovers_bp.post("/my-handovers/<int:handover_id>/respond")
@login_required
def respond_to_handover(handover_id):
    decision = request.form.get("decision", "").strip().lower()
    response_note = request.form.get("response_note", "").strip()
    if decision not in {"accepted", "declined"} or len(response_note) > 500:
        abort(400)
    db = get_db()
    handover = db.execute(
        "SELECT h.*,owner.full_name AS owner_name FROM leave_request_handovers h "
        "JOIN employees owner ON owner.id=h.employee_id "
        "WHERE h.id=? AND h.backup_employee_id=? AND h.status='pending'",
        (handover_id, session["employee_id"]),
    ).fetchone()
    if handover is None:
        flash("This handover is no longer pending or is not assigned to you.", "warning")
        return redirect(url_for("handovers.my_handovers"))
    cursor = db.execute(
        "UPDATE leave_request_handovers SET status=?,response_note=?,responded_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP "
        "WHERE id=? AND backup_employee_id=? AND status='pending'",
        (decision, response_note, handover_id, session["employee_id"]),
    )
    if cursor.rowcount:
        from app.notifications import add_notification
        add_notification(
            db, handover["employee_id"], "Leave handover " + decision,
            session.get("full_name", "Your colleague") + " " + decision + " your handover request.",
            "/leaves/" + str(handover["leave_request_id"]) + "/history",
        )
        from app.audit import record_event
        record_event(
            db, session["employee_id"], "leave_handover_" + decision,
            "leave_request", handover["leave_request_id"],
            response_note or "Handover " + decision,
        )
        db.commit()
        flash("Handover " + decision + ".", "success")
    else:
        db.rollback()
        flash("This handover has already been answered.", "warning")
    return redirect(url_for("handovers.my_handovers"))
