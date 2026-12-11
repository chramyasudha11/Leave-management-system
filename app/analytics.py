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
    sql=(
        "SELECT CAST(substr(start_date,6,2) AS INTEGER) AS month, COUNT(*) AS request_count, "
        "COALESCE(SUM(total_days),0) AS leave_days, "
        "SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) AS approved_count, "
        "SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) AS rejected_count "
        "FROM leave_requests WHERE substr(start_date,1,4)=?"
    )
    params=[str(year)]
    if session.get("role")!="admin":
        sql+=" AND employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=?)"
        params.append(session["employee_id"])
    rows=get_db().execute(sql+" GROUP BY substr(start_date,6,2) ORDER BY month",params).fetchall()
    monthly={row["month"]:row for row in rows}
    values=[{"month":m,"request_count":monthly[m]["request_count"] if m in monthly else 0,"leave_days":monthly[m]["leave_days"] if m in monthly else 0,"approved_count":monthly[m]["approved_count"] if m in monthly else 0,"rejected_count":monthly[m]["rejected_count"] if m in monthly else 0} for m in range(1,13)]
    return render_template("analytics/monthly.html",year=year,months=values)
