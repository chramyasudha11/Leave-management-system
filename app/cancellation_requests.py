from datetime import date
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from app.auth import login_required, role_required
from app.db import get_db

cancellation_requests_bp = Blueprint("cancellation_requests", __name__)


@cancellation_requests_bp.post("/leaves/<int:request_id>/cancellation-request")
@login_required
def request_approved_leave_cancellation(request_id):
    db = get_db()
    reason = request.form.get("reason", "").strip()
    leave = db.execute(
        "SELECT id, start_date FROM leave_requests WHERE id=? AND employee_id=? AND status='approved'",
        (request_id, session["employee_id"]),
    ).fetchone()
    if leave is None:
        flash("Only your own approved leave can be submitted for cancellation.", "error")
        return redirect(url_for("leaves.list_requests"))
    if date.fromisoformat(leave["start_date"]) <= date.today():
        flash("Cancellation requests are available only before the approved leave starts.", "error")
        return redirect(url_for("leaves.list_requests"))
    if len(reason) < 5 or len(reason) > 1000:
        flash("Explain the cancellation reason using 5 to 1000 characters.", "error")
        return redirect(url_for("leaves.list_requests"))
    pending = db.execute(
        "SELECT id FROM leave_cancellation_requests WHERE leave_request_id=? AND status='pending'",
        (request_id,),
    ).fetchone()
    if pending:
        flash("A cancellation request is already awaiting review.", "warning")
        return redirect(url_for("leaves.list_requests"))
    cursor = db.execute(
        "INSERT INTO leave_cancellation_requests(leave_request_id,employee_id,reason) VALUES(?,?,?)",
        (request_id, session["employee_id"], reason),
    )
    from app.audit import record_event
    from app.notifications import add_notification
    record_event(db, session["employee_id"], "leave_cancellation_requested", "leave_request", request_id, reason)
    reviewers = db.execute(
        "SELECT DISTINCT e.id FROM employees e WHERE e.is_active=1 AND e.role='admin' "
        "UNION SELECT DISTINCT t.manager_id FROM team_members tm JOIN teams t ON t.id=tm.team_id "
        "JOIN employees e ON e.id=t.manager_id WHERE tm.employee_id=? AND e.is_active=1 "
        "UNION SELECT DISTINCT d.delegate_id FROM approval_delegations d "
        "JOIN team_members tm ON tm.team_id IN (SELECT team_id FROM team_members WHERE employee_id=?) "
        "JOIN teams t ON t.id=tm.team_id AND t.manager_id=d.manager_id "
        "JOIN employees e ON e.id=d.delegate_id WHERE tm.employee_id=? AND e.is_active=1 "
        "AND date('now') BETWEEN d.starts_on AND d.ends_on",
        (session["employee_id"], session["employee_id"], session["employee_id"]),
    ).fetchall()
    for reviewer in reviewers:
        add_notification(db, reviewer["id"], "Leave cancellation requested",
                         session.get("full_name", "An employee") + " requested cancellation of approved leave.",
                         "/cancellation-approvals")
    db.commit()
    flash("Your cancellation request has been sent for approval.", "success")
    return redirect(url_for("leaves.list_requests"))


@cancellation_requests_bp.get("/cancellation-approvals")
@role_required("manager", "admin")
def cancellation_approval_queue():
    db = get_db()
    clauses = ["cr.status='pending'"]
    params = []
    if session.get("role") != "admin":
        clauses.append(
            "cr.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id "
            "WHERE t.manager_id=? OR t.manager_id IN (SELECT manager_id FROM approval_delegations "
            "WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on))"
        )
        params.extend([session["employee_id"], session["employee_id"]])
    search = request.args.get("q", "").strip()[:100]
    from_date = request.args.get("from_date", "").strip()
    to_date = request.args.get("to_date", "").strip()
    sort = request.args.get("sort", "oldest").strip()
    if sort not in {"oldest", "newest"}:
        sort = "oldest"
    try:
        start_value = date.fromisoformat(from_date) if from_date else None
        end_value = date.fromisoformat(to_date) if to_date else None
    except ValueError:
        start_value = end_value = None
        from_date = to_date = ""
        flash("Enter valid dates for the cancellation request filter.", "warning")
    if start_value and end_value and start_value > end_value:
        start_value, end_value = end_value, start_value
        from_date, to_date = start_value.isoformat(), end_value.isoformat()
        flash("The date range was reordered.", "warning")
    if search:
        clauses.append("(e.full_name LIKE ? OR e.email LIKE ?)")
        params.extend(["%" + search + "%", "%" + search + "%"])
    if from_date:
        clauses.append("date(cr.created_at)>=date(?)")
        params.append(from_date)
    if to_date:
        clauses.append("date(cr.created_at)<=date(?)")
        params.append(to_date)
    where = " WHERE " + " AND ".join(clauses)
    joins = (" FROM leave_cancellation_requests cr JOIN leave_requests lr ON lr.id=cr.leave_request_id "
             "JOIN employees e ON e.id=cr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id")
    total = db.execute("SELECT COUNT(*)" + joins + where, params).fetchone()[0]
    per_page = 15
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(request.args.get("page", 1, type=int), pages))
    direction = "DESC" if sort == "newest" else "ASC"
    rows = db.execute(
        "SELECT cr.id AS cancellation_id, cr.reason AS cancellation_reason, cr.created_at AS requested_at, "
        "lr.id AS leave_id, lr.start_date, lr.end_date, lr.total_days, lr.reason AS leave_reason, "
        "e.full_name AS employee_name, e.email, lt.name AS leave_type" + joins + where +
        " ORDER BY cr.created_at " + direction + ", cr.id " + direction + " LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page],
    ).fetchall()
    return render_template("approvals/cancellations.html", requests=rows, total=total,
                           page=page, pages=pages, search=search, from_date=from_date,
                           to_date=to_date, sort=sort)


@cancellation_requests_bp.post("/cancellation-approvals/<int:cancellation_id>")
@role_required("manager", "admin")
def decide_cancellation_request(cancellation_id):
    decision = request.form.get("decision", "").strip().lower()
    comment = request.form.get("reviewer_comment", "").strip()
    if decision not in {"approved", "rejected"}:
        abort(400)
    if decision == "rejected" and not comment:
        flash("Add a comment explaining why the cancellation was rejected.", "error")
        return redirect(url_for("cancellation_requests.cancellation_approval_queue"))
    db = get_db()
    row = db.execute(
        "SELECT cr.*, lr.status AS leave_status, lr.start_date FROM leave_cancellation_requests cr "
        "JOIN leave_requests lr ON lr.id=cr.leave_request_id WHERE cr.id=? AND cr.status='pending'",
        (cancellation_id,),
    ).fetchone()
    if row is None:
        flash("This cancellation request is no longer pending.", "warning")
        return redirect(url_for("cancellation_requests.cancellation_approval_queue"))
    from app.approvals import can_review_employee
    if not can_review_employee(db, row["employee_id"]):
        flash("You are not assigned to review this employee's cancellation request.", "error")
        return redirect(url_for("cancellation_requests.cancellation_approval_queue"))
    if row["leave_status"] != "approved" or date.fromisoformat(row["start_date"]) <= date.today():
        db.execute(
            "UPDATE leave_cancellation_requests SET status='rejected',reviewer_comment=?,reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'",
            ("The approved leave is no longer eligible for cancellation.", session["employee_id"], cancellation_id),
        )
        db.commit()
        flash("The leave is no longer eligible for cancellation.", "warning")
        return redirect(url_for("cancellation_requests.cancellation_approval_queue"))
    cursor = db.execute(
        "UPDATE leave_cancellation_requests SET status=?,reviewer_comment=?,reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP "
        "WHERE id=? AND status='pending'",
        (decision, comment, session["employee_id"], cancellation_id),
    )
    if cursor.rowcount:
        if decision == "approved":
            db.execute(
                "UPDATE leave_requests SET status='cancelled' WHERE id=? AND status='approved'",
                (row["leave_request_id"],),
            )
        from app.audit import record_event
        from app.notifications import add_notification
        record_event(db, session["employee_id"], "leave_cancellation_" + decision,
                     "leave_request", row["leave_request_id"], comment)
        add_notification(db, row["employee_id"], "Leave cancellation " + decision,
                         "Your request to cancel approved leave was " + decision + ".",
                         "/leaves")
        db.commit()
        flash("Cancellation request " + decision + ".", "success")
    else:
        db.rollback()
        flash("This cancellation request is no longer pending.", "warning")
    return redirect(url_for("cancellation_requests.cancellation_approval_queue"))
