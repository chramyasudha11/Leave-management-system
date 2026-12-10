import calendar
from datetime import date
from flask import Blueprint, render_template, request, session
from app.auth import login_required
from app.db import get_db

calendar_bp=Blueprint("leave_calendar",__name__,url_prefix="/calendar")


@calendar_bp.get("/")
@login_required
def my_calendar():
    today=date.today()
    year=request.args.get("year",today.year,type=int)
    month=request.args.get("month",today.month,type=int)
    if year<2000 or year>2100 or month<1 or month>12:
        year,month=today.year,today.month
    status=request.args.get("status","all").strip().lower()
    if status not in {"all","pending","approved"}:
        status="all"
    first=date(year,month,1)
    last=date(year,month,calendar.monthrange(year,month)[1])
    sql=("SELECT lr.*,lt.name AS leave_type FROM leave_requests lr JOIN leave_types lt ON lt.id=lr.leave_type_id "
         "WHERE lr.employee_id=? AND lr.status IN ('pending','approved') AND lr.start_date<=? AND lr.end_date>=?")
    params=[session["employee_id"],last.isoformat(),first.isoformat()]
    if status in {"pending","approved"}:
        sql+=" AND lr.status=?"
        params.append(status)
    rows=get_db().execute(sql+" ORDER BY lr.start_date",params).fetchall()
    holidays=get_db().execute("SELECT holiday_date,name FROM holidays WHERE holiday_date BETWEEN ? AND ? ORDER BY holiday_date",(first.isoformat(),last.isoformat())).fetchall()
    return render_template("calendar/mine.html",year=year,month=month,month_name=calendar.month_name[month],requests=rows,holidays=holidays,status=status,previous_year=year if month>1 else year-1,previous_month=month-1 if month>1 else 12,next_year=year if month<12 else year+1,next_month=month+1 if month<12 else 1)
