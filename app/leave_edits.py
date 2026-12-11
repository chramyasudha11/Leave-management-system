from datetime import date, timedelta
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import login_required
from app.db import get_db
from app.leaves import business_days
from app.workweek import get_working_weekdays

leave_edits_bp=Blueprint("leave_edits",__name__)


@leave_edits_bp.route("/leaves/<int:request_id>/edit",methods=("GET","POST"))
@login_required
def edit_request(request_id):
    db=get_db()
    item=db.execute("SELECT * FROM leave_requests WHERE id=? AND employee_id=?",(request_id,session["employee_id"])).fetchone()
    if item is None:
        flash("Leave request was not found.","error")
        return redirect(url_for("leaves.list_requests"))
    if item["status"]!="pending" or date.fromisoformat(item["start_date"])<=date.today():
        flash("Only future pending requests can be edited.","warning")
        return redirect(url_for("leaves.list_requests"))
    leave_types=db.execute("SELECT id,name FROM leave_types WHERE is_active=1 ORDER BY name").fetchall()
    if request.method=="POST":
        leave_type_id=request.form.get("leave_type_id",type=int)
        reason=request.form.get("reason","").strip()
        try:
            start=date.fromisoformat(request.form.get("start_date",""))
            end=date.fromisoformat(request.form.get("end_date",""))
        except ValueError:
            start=end=None
        if not start or not end or end<start or start<date.today() or not reason or not leave_type_id:
            flash("Enter a valid future date range, leave type and reason.","error")
        else:
            holidays={date.fromisoformat(r["holiday_date"]) for r in db.execute("SELECT holiday_date FROM holidays").fetchall()}
            days=business_days(start,end,holidays,get_working_weekdays())
            blackout=db.execute(
                "SELECT name FROM leave_blackout_periods WHERE NOT(end_date < ? OR start_date > ?) LIMIT 1",
                (start.isoformat(),end.isoformat())
            ).fetchone()
            targeted_blackout=db.execute(
                "SELECT name FROM leave_blackout_rules r WHERE NOT(r.end_date < ? OR r.start_date > ?) "
                "AND (r.leave_type_id IS NULL OR r.leave_type_id=?) "
                "AND (r.team_id IS NULL OR EXISTS (SELECT 1 FROM team_members tm WHERE tm.team_id=r.team_id AND tm.employee_id=?)) "
                "LIMIT 1",
                (start.isoformat(),end.isoformat(),leave_type_id,session["employee_id"])
            ).fetchone()
            policy=db.execute("SELECT annual_days FROM leave_types WHERE id=? AND is_active=1",(leave_type_id,)).fetchone()
            rules=db.execute("SELECT minimum_notice_days,maximum_advance_days FROM leave_type_request_rules WHERE leave_type_id=?",(leave_type_id,)).fetchone()
            minimum_notice=rules["minimum_notice_days"] if rules else 0
            maximum_advance=rules["maximum_advance_days"] if rules else 3650
            outside_notice = start < date.today() + timedelta(days=minimum_notice) or start > date.today() + timedelta(days=maximum_advance)
            overlap=db.execute("SELECT 1 FROM leave_requests WHERE employee_id=? AND id<>? AND status IN ('pending','approved') AND NOT(end_date<? OR start_date>?)",(session["employee_id"],request_id,start.isoformat(),end.isoformat())).fetchone()
            used=db.execute("SELECT COALESCE(SUM(total_days),0) FROM leave_requests WHERE employee_id=? AND leave_type_id=? AND status='approved'",(session["employee_id"],leave_type_id)).fetchone()[0]
            pending=db.execute("SELECT COALESCE(SUM(total_days),0) FROM leave_requests WHERE employee_id=? AND leave_type_id=? AND status='pending' AND id<>?",(session["employee_id"],leave_type_id,request_id)).fetchone()[0]
            if days<1 or not policy or outside_notice or blackout or targeted_blackout or overlap or days+used+pending>policy["annual_days"]:
                flash("The updated request conflicts with another leave or blackout, violates the policy notice window, or exceeds its allowance.","error")
            else:
                cursor=db.execute("UPDATE leave_requests SET leave_type_id=?,start_date=?,end_date=?,total_days=?,reason=? WHERE id=? AND employee_id=? AND status='pending'",(leave_type_id,start.isoformat(),end.isoformat(),days,reason,request_id,session["employee_id"]))
                if cursor.rowcount:
                    from app.audit import record_event
                    record_event(db,session["employee_id"],"leave_request_edited","leave_request",request_id,"Updated pending request")
                    db.commit()
                    flash("Pending leave request updated.","success")
                    return redirect(url_for("leaves.list_requests"))
                db.rollback()
                flash("This request is no longer pending.","warning")
    return render_template("leaves/edit.html",item=item,leave_types=leave_types,current_date=date.today().isoformat())
