from datetime import date
from flask import Blueprint, render_template, request, session
from app.auth import role_required
from app.db import get_db

analytics_bp=Blueprint("analytics",__name__,url_prefix="/analytics")


@analytics_bp.get("/")
@role_required("manager","admin")
def monthly_analytics():
    today=date.today()
    year=request.args.get("year",today.year,type=int)
    if year<2000 or year>2100:
        year=today.year
    db=get_db()
    leave_types=db.execute("SELECT id,name FROM leave_types WHERE is_active=1 ORDER BY name").fetchall()
    leave_type_id=request.args.get("leave_type_id",type=int)
    valid_ids={item["id"] for item in leave_types}
    if leave_type_id not in valid_ids:
        leave_type_id=None
    sql=(
        "SELECT CAST(substr(l.start_date,6,2) AS INTEGER) AS month, COUNT(*) AS request_count, "
        "COALESCE(SUM(l.total_days),0) AS leave_days, "
        "SUM(CASE WHEN l.status='approved' THEN 1 ELSE 0 END) AS approved_count, "
        "SUM(CASE WHEN l.status='rejected' THEN 1 ELSE 0 END) AS rejected_count "
        "FROM leave_requests l WHERE substr(l.start_date,1,4)=?"
    )
    params=[str(year)]
    if leave_type_id:
        sql+=" AND l.leave_type_id=?"
        params.append(leave_type_id)
    if session.get("role")!="admin":
        sql+=" AND l.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=?)"
        params.append(session["employee_id"])
    rows=db.execute(sql+" GROUP BY substr(l.start_date,6,2) ORDER BY month",params).fetchall()
    monthly={row["month"]:row for row in rows}
    values=[{"month":m,"request_count":monthly[m]["request_count"] if m in monthly else 0,"leave_days":monthly[m]["leave_days"] if m in monthly else 0,"approved_count":monthly[m]["approved_count"] if m in monthly else 0,"rejected_count":monthly[m]["rejected_count"] if m in monthly else 0} for m in range(1,13)]
    return render_template("analytics/monthly.html",year=year,months=values,leave_types=leave_types,leave_type_id=leave_type_id)


@analytics_bp.get("/export.csv")
@role_required("manager","admin")
def export_monthly_analytics():
    import csv
    import io
    from flask import make_response
    today=date.today()
    year=request.args.get("year",today.year,type=int)
    if year<2000 or year>2100:
        year=today.year
    db=get_db()
    leave_type_id=request.args.get("leave_type_id",type=int)
    valid=db.execute("SELECT id FROM leave_types WHERE id=? AND is_active=1",(leave_type_id,)).fetchone() if leave_type_id else None
    if not valid:
        leave_type_id=None
    sql=("SELECT CAST(substr(l.start_date,6,2) AS INTEGER) AS month,COUNT(*) AS request_count,"
         "COALESCE(SUM(l.total_days),0) AS leave_days,"
         "SUM(CASE WHEN l.status='approved' THEN 1 ELSE 0 END) AS approved_count,"
         "SUM(CASE WHEN l.status='rejected' THEN 1 ELSE 0 END) AS rejected_count "
         "FROM leave_requests l WHERE substr(l.start_date,1,4)=?")
    params=[str(year)]
    if leave_type_id:
        sql+=" AND l.leave_type_id=?"
        params.append(leave_type_id)
    if session.get("role")!="admin":
        sql+=" AND l.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=?)"
        params.append(session["employee_id"])
    rows=db.execute(sql+" GROUP BY substr(l.start_date,6,2) ORDER BY month",params).fetchall()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["Year","Month","Requests","Leave days","Approved","Rejected"])
    for row in rows:
        writer.writerow([year,row["month"],row["request_count"],row["leave_days"],row["approved_count"],row["rejected_count"]])
    response=make_response(output.getvalue())
    response.headers["Content-Type"]="text/csv; charset=utf-8"
    response.headers["Content-Disposition"]="attachment; filename=monthly-leave-analytics.csv"
    return response
