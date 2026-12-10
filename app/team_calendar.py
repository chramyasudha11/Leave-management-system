import calendar
from datetime import date
from flask import Blueprint, render_template, request, session
from app.auth import role_required
from app.db import get_db

team_calendar_bp=Blueprint("team_calendar",__name__,url_prefix="/team-calendar")


@team_calendar_bp.get("/")
@role_required("manager","admin")
def view_team_calendar():
    today=date.today()
    year=request.args.get("year",today.year,type=int)
    month=request.args.get("month",today.month,type=int)
    if year<2000 or year>2100 or month<1 or month>12:
        year,month=today.year,today.month
    first=date(year,month,1)
    last=date(year,month,calendar.monthrange(year,month)[1])
    sql=("SELECT lr.id,lr.start_date,lr.end_date,lr.total_days,lr.status,e.full_name,lt.name AS leave_type "
         "FROM leave_requests lr JOIN employees e ON e.id=lr.employee_id JOIN leave_types lt ON lt.id=lr.leave_type_id "
         "WHERE lr.status IN ('pending','approved') AND lr.start_date<=? AND lr.end_date>=?")
    params=[last.isoformat(),first.isoformat()]
    if session.get("role")!="admin":
        sql+=" AND lr.employee_id IN (SELECT tm.employee_id FROM team_members tm JOIN teams t ON t.id=tm.team_id WHERE t.manager_id=?)"
        params.append(session["employee_id"])
    rows=get_db().execute(sql+" ORDER BY lr.start_date,e.full_name",params).fetchall()
    return render_template("calendar/team.html",requests=rows,year=year,month=month,month_name=calendar.month_name[month],previous_year=year if month>1 else year-1,previous_month=month-1 if month>1 else 12,next_year=year if month<12 else year+1,next_month=month+1 if month<12 else 1)
