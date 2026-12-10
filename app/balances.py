from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

balances_bp=Blueprint("balances",__name__,url_prefix="/admin/leave-balances")


@balances_bp.route("/",methods=("GET","POST"))
@role_required("admin")
def manage_balances():
    db=get_db()
    if request.method=="POST":
        employee_id=request.form.get("employee_id",type=int)
        leave_type_id=request.form.get("leave_type_id",type=int)
        year=request.form.get("balance_year",type=int)
        days=request.form.get("adjustment_days",type=int)
        reason=request.form.get("reason","").strip()
        employee=db.execute("SELECT id FROM employees WHERE id=? AND is_active=1",(employee_id,)).fetchone()
        policy=db.execute("SELECT id FROM leave_types WHERE id=?",(leave_type_id,)).fetchone()
        if not employee or not policy or year is None or year<2000 or year>2100 or days in (None,0) or not reason:
            flash("Choose an active employee, leave type, valid year, non-zero adjustment and reason.","error")
        else:
            db.execute("INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(?,?,?,?,?,?)",(employee_id,leave_type_id,year,days,reason,session["employee_id"]))
            from app.audit import record_event
            record_event(db,session["employee_id"],"leave_balance_adjusted","employee_leave_balance",employee_id,str(days)+" days: "+reason)
            db.commit()
            flash("Leave balance adjustment recorded.","success")
    employees=db.execute("SELECT id,full_name,email FROM employees WHERE is_active=1 ORDER BY full_name").fetchall()
    types=db.execute("SELECT id,name FROM leave_types ORDER BY name").fetchall()
    employee_filter=request.args.get('employee','').strip()[:100]
    year_filter=request.args.get('year','').strip()
    clauses=[]
    params=[]
    if employee_filter:
        clauses.append('(e.full_name LIKE ? OR e.email LIKE ?)')
        params.extend(['%'+employee_filter+'%','%'+employee_filter+'%'])
    if year_filter.isdigit() and len(year_filter)==4:
        clauses.append('a.balance_year=?')
        params.append(int(year_filter))
    where=(' WHERE '+' AND '.join(clauses)) if clauses else ''
    rows=db.execute("SELECT a.*,e.full_name,e.email,lt.name AS leave_type,actor.full_name AS admin_name FROM leave_balance_adjustments a JOIN employees e ON e.id=a.employee_id JOIN leave_types lt ON lt.id=a.leave_type_id LEFT JOIN employees actor ON actor.id=a.created_by"+where+" ORDER BY a.created_at DESC,a.id DESC LIMIT 500",params).fetchall()
    return render_template("admin/leave_balances.html",employees=employees,leave_types=types,adjustments=rows,current_year=date.today().year,employee_filter=employee_filter,year_filter=year_filter)

@balances_bp.get('/export.csv')
@role_required('admin')
def export_adjustments():
    import csv
    import io
    from flask import make_response
    employee_filter=request.args.get('employee','').strip()[:100]
    year_filter=request.args.get('year','').strip()
    clauses=[]
    params=[]
    if employee_filter:
        clauses.append('(e.full_name LIKE ? OR e.email LIKE ?)')
        params.extend(['%'+employee_filter+'%','%'+employee_filter+'%'])
    if year_filter.isdigit() and len(year_filter)==4:
        clauses.append('a.balance_year=?')
        params.append(int(year_filter))
    where=(' WHERE '+' AND '.join(clauses)) if clauses else ''
    rows=get_db().execute("SELECT a.id,e.full_name,e.email,lt.name AS leave_type,a.balance_year,a.adjustment_days,a.reason,actor.full_name AS admin_name,a.created_at FROM leave_balance_adjustments a JOIN employees e ON e.id=a.employee_id JOIN leave_types lt ON lt.id=a.leave_type_id LEFT JOIN employees actor ON actor.id=a.created_by"+where+" ORDER BY a.created_at DESC,a.id DESC",params).fetchall()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(['Adjustment ID','Employee','Email','Leave type','Year','Days','Reason','Recorded by','Created at'])
    def safe_csv_cell(value):
        text = str(value if value is not None else "")
        if text.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            return "'" + text
        return text
    for row in rows:
        writer.writerow([row['id'],safe_csv_cell(row['full_name']),safe_csv_cell(row['email']),safe_csv_cell(row['leave_type']),row['balance_year'],row['adjustment_days'],safe_csv_cell(row['reason']),safe_csv_cell(row['admin_name'] or 'Unknown'),row['created_at']])
    response=make_response(output.getvalue())
    response.headers['Content-Type']='text/csv; charset=utf-8'
    response.headers['Content-Disposition']='attachment; filename=leave-balance-adjustments.csv'
    return response
