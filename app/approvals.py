from datetime import date
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from app.auth import login_required, role_required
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
@role_required("manager", "admin")
def approval_queue():
    db=get_db()
    search=request.args.get("q","").strip()
    leave_type=request.args.get("leave_type","").strip()
    from_date=request.args.get("from_date","").strip()
    to_date=request.args.get("to_date","").strip()
    sort=request.args.get("sort","oldest").strip()
    order_by={"oldest":"lr.created_at ASC, lr.id ASC","newest":"lr.created_at DESC, lr.id DESC","soonest":"lr.start_date ASC, lr.id ASC","latest":"lr.start_date DESC, lr.id DESC"}.get(sort,"lr.created_at ASC, lr.id ASC")
    if sort not in {"oldest","newest","soonest","latest"}:
        sort="oldest"
    clauses=["lr.status='pending'"]
    params=[]
    if search:
        clauses.append("(e.full_name LIKE ? OR e.email LIKE ?)")
        params.extend(["%"+search+"%","%"+search+"%"])
    if leave_type.isdigit():
        clauses.append("lr.leave_type_id=?")
        params.append(int(leave_type))
    try:
        from_value = date.fromisoformat(from_date) if from_date else None
        to_value = date.fromisoformat(to_date) if to_date else None
    except ValueError:
        from_value = to_value = None
        from_date = to_date = ""
        flash("Enter valid dates for the approval date range. The invalid range was cleared.", "warning")
    if from_value and to_value and from_value > to_value:
        from_value, to_value = to_value, from_value
        from_date, to_date = from_value.isoformat(), to_value.isoformat()
        flash("The date range was reversed, so the dates have been reordered.", "warning")
    if from_date:
        clauses.append("lr.start_date>=?")
        params.append(from_date)
    if to_date:
        clauses.append("lr.start_date<=?")
        params.append(to_date)
    if session.get("role")!="admin":
        active=db.execute("SELECT 1 FROM teams WHERE manager_id=? UNION SELECT 1 FROM approval_delegations WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on LIMIT 1",(session["employee_id"],session["employee_id"])).fetchone()
        if not active:
            flash("You do not have an active team approval assignment.","error")
            return redirect(url_for("dashboard.employee_dashboard"))
        clauses.append("lr.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=? OR t.manager_id IN (SELECT manager_id FROM approval_delegations WHERE delegate_id=? AND date('now') BETWEEN starts_on AND ends_on))")
        params.extend([session["employee_id"],session["employee_id"]])
    where=" WHERE "+" AND ".join(clauses)
    total=db.execute("SELECT COUNT(*) FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id"+where,params).fetchone()[0]
    per_page=20
    pages=max(1,(total+per_page-1)//per_page)
    page=max(1,min(request.args.get("page",1,type=int),pages))
    rows=db.execute(
        "SELECT lr.*,e.full_name AS employee_name,e.email,lt.name AS leave_type, "
        "CAST(julianday('now')-julianday(lr.created_at) AS INTEGER) AS waiting_days, "
        "(SELECT COALESCE(MIN(p.max_concurrent_leave),0) FROM team_coverage_policies p "
        "JOIN team_members policy_member ON policy_member.team_id=p.team_id "
        "WHERE policy_member.employee_id=lr.employee_id) AS coverage_limit, "
        "(SELECT COALESCE(MIN(COALESCE(s.max_wait_days,3)),3) FROM team_members sla_member "
        "LEFT JOIN team_approval_sla s ON s.team_id=sla_member.team_id "
        "WHERE sla_member.employee_id=lr.employee_id) AS escalation_after_days, ""(SELECT COUNT(*) FROM leave_escalations x WHERE x.leave_request_id=lr.id) AS escalation_count, "
        "(SELECT COUNT(DISTINCT other.employee_id) FROM leave_requests other "
        "JOIN team_members other_member ON other_member.employee_id=other.employee_id "
        "JOIN team_members requester_member ON requester_member.team_id=other_member.team_id "
        "WHERE requester_member.employee_id=lr.employee_id AND other.employee_id<>lr.employee_id "
        "AND other.status='approved' AND NOT(other.end_date<lr.start_date OR other.start_date>lr.end_date)) AS approved_team_overlap, "
        "(SELECT COUNT(DISTINCT other.employee_id) FROM leave_requests other "
        "JOIN team_members other_member ON other_member.employee_id=other.employee_id "
        "JOIN team_members requester_member ON requester_member.team_id=other_member.team_id "
        "WHERE requester_member.employee_id=lr.employee_id AND other.employee_id<>lr.employee_id "
        "AND other.status='pending' AND NOT(other.end_date<lr.start_date OR other.start_date>lr.end_date)) AS pending_team_overlap "
        "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id "
        "JOIN leave_types lt ON lt.id=lr.leave_type_id"+where+" ORDER BY "+order_by+" LIMIT ? OFFSET ?",
        params+[per_page,(page-1)*per_page]
    ).fetchall()
    leave_types=db.execute("SELECT id,name FROM leave_types ORDER BY name").fetchall()
    return render_template("approvals/queue.html",requests=rows,leave_types=leave_types,page=page,pages=pages,total=total,sort=sort)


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
    owner=db.execute("SELECT employee_id,start_date,end_date FROM leave_requests WHERE id=? AND status='pending'",(request_id,)).fetchone()
    if owner and not can_review_employee(db,owner["employee_id"]):
        flash("You are not assigned to review this employee's requests.","error")
        return redirect(url_for("approvals.approval_queue"))
    if not owner:
        flash("This request is no longer pending or does not exist.","warning")
        return redirect(url_for("approvals.approval_queue"))
    if decision == "approved":
        capacity_conflict = db.execute(
            "SELECT t.name,p.max_concurrent_leave,COUNT(DISTINCT other.employee_id) AS approved_count "
            "FROM team_coverage_policies p JOIN teams t ON t.id=p.team_id "
            "JOIN team_members own ON own.team_id=t.id AND own.employee_id=? "
            "LEFT JOIN team_members member ON member.team_id=t.id "
            "LEFT JOIN leave_requests other ON other.employee_id=member.employee_id "
            "AND other.employee_id<>? AND other.status='approved' "
            "AND NOT(other.end_date<? OR other.start_date>?) "
            "GROUP BY t.id HAVING COUNT(DISTINCT other.employee_id)>=p.max_concurrent_leave "
            "ORDER BY t.name LIMIT 1",
            (owner["employee_id"], owner["employee_id"], owner["start_date"], owner["end_date"]),
        ).fetchone()
        if capacity_conflict:
            flash(
                "Approval would exceed the leave capacity for team " + capacity_conflict["name"] +
                " (" + str(capacity_conflict["approved_count"]) + " already approved; limit " +
                str(capacity_conflict["max_concurrent_leave"]) + ").",
                "error",
            )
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
