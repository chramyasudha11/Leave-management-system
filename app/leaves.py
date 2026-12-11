from datetime import date, timedelta
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import login_required, role_required
from app.db import get_db
from app.workweek import get_working_weekdays

leaves_bp = Blueprint("leaves", __name__)


def business_days(start, end, holidays=None, working_weekdays=None):
    holidays = holidays or set()
    working_weekdays = set(range(5)) if working_weekdays is None else working_weekdays
    days = 0
    current = start
    while current <= end:
        if current.weekday() in working_weekdays and current not in holidays:
            days += 1
        current = date.fromordinal(current.toordinal() + 1)
    return days


@leaves_bp.get("/leaves")
@login_required
def list_requests():
    db = get_db()
    status_filter = request.args.get("status", "").strip().lower()
    year_filter = request.args.get("year", "").strip()
    sort = request.args.get("sort", "newest").strip()
    order_by = {"newest": "lr.created_at DESC, lr.id DESC", "oldest": "lr.created_at ASC, lr.id ASC", "soonest": "lr.start_date ASC, lr.id ASC", "latest": "lr.start_date DESC, lr.id DESC"}.get(sort, "lr.created_at DESC, lr.id DESC")
    if sort not in {"newest", "oldest", "soonest", "latest"}:
        sort = "newest"
    clauses = ["lr.employee_id = ?"]
    params = [session["employee_id"]]
    if status_filter in {"pending", "approved", "rejected", "cancelled"}:
        clauses.append("lr.status = ?")
        params.append(status_filter)
    if year_filter.isdigit() and len(year_filter) == 4:
        clauses.append("substr(lr.start_date, 1, 4) = ?")
        params.append(year_filter)
    where = " WHERE " + " AND ".join(clauses)
    total = db.execute(
        "SELECT COUNT(*) FROM leave_requests lr" + where, params
    ).fetchone()[0]
    per_page = 10
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(request.args.get("page", 1, type=int), pages))
    requests = db.execute(
        "SELECT lr.*, lt.name AS leave_type FROM leave_requests lr "
        "JOIN leave_types lt ON lt.id = lr.leave_type_id" + where +
        " ORDER BY " + order_by + " LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page],
    ).fetchall()
    leave_types = db.execute(
        "SELECT lt.*,EXISTS(SELECT 1 FROM leave_policy_acknowledgements a "
        "WHERE a.employee_id=? AND a.leave_type_id=lt.id AND a.policy_version=lt.policy_version) AS policy_acknowledged "
        "FROM leave_types lt WHERE lt.is_active=1 ORDER BY lt.name",
        (session["employee_id"],),
    ).fetchall()
    resubmit_source = None
    resubmit_id = request.args.get("resubmit", type=int)
    if resubmit_id:
        resubmit_source = db.execute(
            "SELECT id,leave_type_id,reason FROM leave_requests WHERE id=? AND employee_id=? AND status='rejected'",
            (resubmit_id, session["employee_id"]),
        ).fetchone()
        if resubmit_source is None:
            flash("Only your own rejected requests can be resubmitted.", "warning")
    balance_year=date.today().year
    balances = db.execute(
        "SELECT lt.id,lt.name,lt.annual_days+COALESCE((SELECT SUM(a.adjustment_days) FROM leave_balance_adjustments a WHERE a.employee_id=? AND a.leave_type_id=lt.id AND a.balance_year=?),0) AS annual_days,"
        "COALESCE(SUM(CASE WHEN lr.status='approved' AND substr(lr.start_date,1,4)=? THEN lr.total_days ELSE 0 END),0) AS used_days, "
        "COALESCE(SUM(CASE WHEN lr.status='pending' AND substr(lr.start_date,1,4)=? THEN lr.total_days ELSE 0 END),0) AS pending_days "
        "FROM leave_types lt LEFT JOIN leave_requests lr ON lr.leave_type_id=lt.id AND lr.employee_id=? "
        "GROUP BY lt.id ORDER BY lt.name",(session["employee_id"],balance_year,str(balance_year),str(balance_year),session["employee_id"])
    ).fetchall()
    return render_template("leaves/list.html", requests=requests, leave_types=leave_types, balances=balances, current_date=date.today().isoformat(), page=page, pages=pages, total=total, status_filter=status_filter, year_filter=year_filter, sort=sort, resubmit_source=resubmit_source)


@leaves_bp.post("/leaves/request")
@login_required
def create_request():
    leave_type_id = request.form.get("leave_type_id", type=int)
    start_raw = request.form.get("start_date", "")
    end_raw = request.form.get("end_date", "")
    reason = request.form.get("reason", "").strip()
    source_request_id = request.form.get("source_request_id", type=int)
    try:
        start = date.fromisoformat(start_raw)
        end = date.fromisoformat(end_raw)
    except ValueError:
        flash("Choose valid start and end dates.", "error")
        return redirect(url_for("leaves.list_requests"))
    if not leave_type_id or end < start or start < date.today() or not reason:
        flash("Check the leave type, future dates and reason.", "error")
        return redirect(url_for("leaves.list_requests"))
    holiday_rows = get_db().execute("SELECT holiday_date FROM holidays").fetchall()
    holidays = {date.fromisoformat(row["holiday_date"]) for row in holiday_rows}
    days = business_days(start, end, holidays, get_working_weekdays())
    if days < 1:
        flash("The selected period must include at least one working day.", "error")
        return redirect(url_for("leaves.list_requests"))
    db = get_db()
    leave_type = db.execute("SELECT * FROM leave_types WHERE id=? AND is_active=1", (leave_type_id,)).fetchone()
    if leave_type is None:
        flash("Select an active leave type.", "error")
        return redirect(url_for("leaves.list_requests"))
    acknowledged = db.execute(
        "SELECT 1 FROM leave_policy_acknowledgements WHERE employee_id=? AND leave_type_id=? AND policy_version=?",
        (session["employee_id"], leave_type_id, leave_type["policy_version"]),
    ).fetchone()
    if acknowledged is None:
        flash("Read and acknowledge the current leave policy before submitting this request.", "error")
        return redirect(url_for("leaves.list_requests"))
    limits = db.execute("SELECT min_days,max_days FROM leave_type_limits WHERE leave_type_id=?", (leave_type_id,)).fetchone()
    minimum = limits["min_days"] if limits else 1
    maximum = limits["max_days"] if limits else 365
    if days < minimum or days > maximum:
        flash("This leave type requires between " + str(minimum) + " and " + str(maximum) + " working days per request.", "error")
        return redirect(url_for("leaves.list_requests"))
    request_rules = db.execute(
        "SELECT minimum_notice_days,maximum_advance_days FROM leave_type_request_rules WHERE leave_type_id=?",
        (leave_type_id,),
    ).fetchone()
    minimum_notice = request_rules["minimum_notice_days"] if request_rules else 0
    maximum_advance = request_rules["maximum_advance_days"] if request_rules else 3650
    if start < date.today() + timedelta(days=minimum_notice):
        flash("This leave type requires at least " + str(minimum_notice) + " calendar days of advance notice.", "error")
        return redirect(url_for("leaves.list_requests"))
    if start > date.today() + timedelta(days=maximum_advance):
        flash("This leave type can only be requested up to " + str(maximum_advance) + " days in advance.", "error")
        return redirect(url_for("leaves.list_requests"))
    blackout = db.execute("SELECT name FROM leave_blackout_periods WHERE NOT(end_date < ? OR start_date > ?) LIMIT 1", (start.isoformat(), end.isoformat())).fetchone()
    if blackout:
        flash("The selected dates overlap a leave blackout period: " + blackout["name"], "error")
        return redirect(url_for("leaves.list_requests"))
    targeted_blackout = db.execute(
        "SELECT name FROM leave_blackout_rules r WHERE NOT(r.end_date < ? OR r.start_date > ?) "
        "AND (r.leave_type_id IS NULL OR r.leave_type_id=?) "
        "AND (r.team_id IS NULL OR EXISTS (SELECT 1 FROM team_members tm WHERE tm.team_id=r.team_id AND tm.employee_id=?)) "
        "LIMIT 1",
        (start.isoformat(), end.isoformat(), leave_type_id, session["employee_id"]),
    ).fetchone()
    if targeted_blackout:
        flash("The selected dates are blocked by the policy: " + targeted_blackout["name"], "error")
        return redirect(url_for("leaves.list_requests"))
    overlap = db.execute(
        "SELECT 1 FROM leave_requests WHERE employee_id=? AND status IN ('pending','approved') AND NOT (end_date < ? OR start_date > ?) LIMIT 1",
        (session["employee_id"], start.isoformat(), end.isoformat()),
    ).fetchone()
    if overlap:
        flash("This request overlaps an existing pending or approved leave.", "error")
        return redirect(url_for("leaves.list_requests"))
    balance_year=start.year
    adjustment=db.execute("SELECT COALESCE(SUM(adjustment_days),0) FROM leave_balance_adjustments WHERE employee_id=? AND leave_type_id=? AND balance_year=?",(session["employee_id"],leave_type_id,balance_year)).fetchone()[0]
    used=db.execute("SELECT COALESCE(SUM(total_days),0) FROM leave_requests WHERE employee_id=? AND leave_type_id=? AND status='approved' AND substr(start_date,1,4)=?",(session["employee_id"],leave_type_id,str(balance_year))).fetchone()[0]
    pending=db.execute("SELECT COALESCE(SUM(total_days),0) FROM leave_requests WHERE employee_id=? AND leave_type_id=? AND status='pending' AND substr(start_date,1,4)=?",(session["employee_id"],leave_type_id,str(balance_year))).fetchone()[0]
    if days + used + pending > leave_type["annual_days"] + adjustment:
        flash("The request exceeds your available leave balance.", "error")
        return redirect(url_for("leaves.list_requests"))
    if source_request_id:
        source = db.execute(
            "SELECT id FROM leave_requests WHERE id=? AND employee_id=? AND status='rejected'",
            (source_request_id, session["employee_id"]),
        ).fetchone()
        if source is None:
            flash("The original rejected request is not available for resubmission.", "error")
            return redirect(url_for("leaves.list_requests"))
    cursor = db.execute(
        "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,resubmitted_from_id) "
        "VALUES(?,?,?,?,?,?,?)",
        (session["employee_id"], leave_type_id, start.isoformat(), end.isoformat(), days, reason, source_request_id),
    )
    from app.audit import record_event
    detail = "Resubmitted from rejected request #" + str(source_request_id) if source_request_id else "Submitted for approval"
    record_event(db, session["employee_id"], "leave_request_resubmitted" if source_request_id else "leave_request_submitted", "leave_request", cursor.lastrowid, detail)
    from app.notifications import add_notification
    reviewers=db.execute(
        "SELECT DISTINCT e.id FROM employees e WHERE e.is_active=1 AND e.role='admin' "
        "UNION SELECT DISTINCT t.manager_id FROM team_members tm JOIN teams t ON t.id=tm.team_id JOIN employees e ON e.id=t.manager_id WHERE tm.employee_id=? AND e.is_active=1 "
        "UNION SELECT DISTINCT d.delegate_id FROM approval_delegations d JOIN team_members tm ON tm.team_id IN (SELECT team_id FROM team_members WHERE employee_id=?) JOIN teams t ON t.id=tm.team_id AND t.manager_id=d.manager_id JOIN employees e ON e.id=d.delegate_id WHERE tm.employee_id=? AND e.is_active=1 AND date('now') BETWEEN d.starts_on AND d.ends_on",
        (session["employee_id"],session["employee_id"],session["employee_id"])
    ).fetchall()
    for reviewer in reviewers:
        add_notification(db,reviewer["id"],"New leave request",session.get("full_name","An employee")+" submitted a leave request.","/approvals")
    db.commit()
    flash("Your leave request has been submitted for approval.", "success")
    return redirect(url_for("leaves.list_requests"))


@leaves_bp.route("/leave-types", methods=("GET", "POST"))
@role_required("admin")
def manage_leave_types():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        annual_days = request.form.get("annual_days", type=int)
        if not name or annual_days is None or annual_days < 0:
            flash("Enter a name and a non-negative annual allowance.", "error")
        else:
            try:
                cursor = db.execute("INSERT INTO leave_types(name,annual_days,description) VALUES(?,?,?)", (name, annual_days, description))
                min_days = request.form.get("min_days", 1, type=int)
                max_days = request.form.get("max_days", 365, type=int)
                notice_days = request.form.get("minimum_notice_days", 0, type=int)
                advance_days = request.form.get("maximum_advance_days", 3650, type=int)
                if min_days < 1 or max_days < min_days or notice_days is None or notice_days < 0 or notice_days > 365 or advance_days is None or advance_days < 1 or advance_days > 3650:
                    db.rollback()
                    flash("Enter valid minimum and maximum request durations.", "error")
                    return redirect(url_for("leaves.manage_leave_types"))
                db.execute("INSERT INTO leave_type_limits(leave_type_id,min_days,max_days) VALUES(?,?,?)", (cursor.lastrowid,min_days,max_days))
                db.execute("INSERT INTO leave_type_request_rules(leave_type_id,minimum_notice_days,maximum_advance_days) VALUES(?,?,?)", (cursor.lastrowid,notice_days,advance_days))
                db.commit()
                flash("Leave type created.", "success")
            except Exception as error:
                db.rollback()
                if "UNIQUE" in str(error).upper():
                    flash("That leave type already exists.", "error")
                else:
                    raise
    leave_types = db.execute("SELECT lt.*,COALESCE(lim.min_days,1) AS min_days,COALESCE(lim.max_days,365) AS max_days,COALESCE(r.minimum_notice_days,0) AS minimum_notice_days,COALESCE(r.maximum_advance_days,3650) AS maximum_advance_days FROM leave_types lt LEFT JOIN leave_type_limits lim ON lim.leave_type_id=lt.id LEFT JOIN leave_type_request_rules r ON r.leave_type_id=lt.id ORDER BY lt.name").fetchall()
    return render_template("leaves/types.html", leave_types=leave_types)



@leaves_bp.post("/leave-types/<int:type_id>/edit")
@role_required("admin")
def edit_leave_type(type_id):
    db=get_db()
    name=request.form.get("name","").strip()
    description=request.form.get("description","").strip()
    annual_days=request.form.get("annual_days",type=int)
    min_days=request.form.get("min_days",type=int)
    max_days=request.form.get("max_days",type=int)
    notice_days=request.form.get("minimum_notice_days",0,type=int)
    advance_days=request.form.get("maximum_advance_days",3650,type=int)
    existing=db.execute(
        "SELECT lt.id,lt.description,lt.annual_days,lt.policy_version,"
        "COALESCE(lim.min_days,1) AS min_days,COALESCE(lim.max_days,365) AS max_days,"
        "COALESCE(r.minimum_notice_days,0) AS minimum_notice_days,"
        "COALESCE(r.maximum_advance_days,3650) AS maximum_advance_days "
        "FROM leave_types lt LEFT JOIN leave_type_limits lim ON lim.leave_type_id=lt.id "
        "LEFT JOIN leave_type_request_rules r ON r.leave_type_id=lt.id WHERE lt.id=?",
        (type_id,),
    ).fetchone()
    if not existing:
        flash("Leave type not found.","error")
    elif not name or annual_days is None or annual_days<0 or min_days is None or max_days is None or min_days<1 or max_days<min_days or notice_days is None or notice_days<0 or notice_days>365 or advance_days is None or advance_days<1 or advance_days>3650:
        flash("Enter a name, non-negative annual allowance and valid duration limits.","error")
    else:
        try:
            policy_changed = (
                description != (existing["description"] or "") or annual_days != existing["annual_days"]
                or min_days != existing["min_days"] or max_days != existing["max_days"]
                or notice_days != existing["minimum_notice_days"]
                or advance_days != existing["maximum_advance_days"]
            )
            db.execute(
                "UPDATE leave_types SET name=?,description=?,annual_days=?,policy_version=policy_version+? WHERE id=?",
                (name,description,annual_days,1 if policy_changed else 0,type_id),
            )
            db.execute("INSERT INTO leave_type_limits(leave_type_id,min_days,max_days) VALUES(?,?,?) ON CONFLICT(leave_type_id) DO UPDATE SET min_days=excluded.min_days,max_days=excluded.max_days",(type_id,min_days,max_days))
            db.execute("INSERT INTO leave_type_request_rules(leave_type_id,minimum_notice_days,maximum_advance_days) VALUES(?,?,?) ON CONFLICT(leave_type_id) DO UPDATE SET minimum_notice_days=excluded.minimum_notice_days,maximum_advance_days=excluded.maximum_advance_days",(type_id,notice_days,advance_days))
            from app.audit import record_event
            record_event(db,session["employee_id"],"leave_policy_updated","leave_type",type_id,"Updated "+name+" policy; version "+str(existing["policy_version"] + (1 if policy_changed else 0)))
            db.commit()
            flash("Leave policy updated.","success")
        except Exception as error:
            db.rollback()
            if "UNIQUE" in str(error).upper():
                flash("Another leave type already uses that name.","error")
            else:
                raise
    return redirect(url_for("leaves.manage_leave_types"))


@leaves_bp.post("/leave-types/<int:type_id>/acknowledge")
@login_required
def acknowledge_leave_policy(type_id):
    db = get_db()
    policy = db.execute(
        "SELECT id,policy_version FROM leave_types WHERE id=? AND is_active=1",
        (type_id,),
    ).fetchone()
    if policy is None:
        flash("This leave policy is unavailable.", "error")
        return redirect(url_for("leaves.list_requests"))
    cursor = db.execute(
        "INSERT OR IGNORE INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(?,?,?)",
        (session["employee_id"], type_id, policy["policy_version"]),
    )
    if cursor.rowcount:
        from app.audit import record_event
        record_event(
            db, session["employee_id"], "leave_policy_acknowledged", "leave_type", type_id,
            "Acknowledged policy version " + str(policy["policy_version"]),
        )
        db.commit()
        flash("Leave policy acknowledged. You can now request this leave type.", "success")
    else:
        db.rollback()
        flash("You have already acknowledged the current version of this policy.", "info")
    return redirect(url_for("leaves.list_requests"))
