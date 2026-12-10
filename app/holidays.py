from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for
from app.auth import role_required
from app.db import get_db

holidays_bp = Blueprint("holidays", __name__, url_prefix="/holidays")


@holidays_bp.route("/", methods=("GET", "POST"))
@role_required("admin")
def manage_holidays():
    db = get_db()
    if request.method == "POST":
        raw_date = request.form.get("holiday_date", "")
        name = request.form.get("name", "").strip()
        try:
            holiday_date = date.fromisoformat(raw_date)
        except ValueError:
            holiday_date = None
        if holiday_date is None or not name:
            flash("Enter a valid date and holiday name.", "error")
        else:
            try:
                db.execute("INSERT INTO holidays(holiday_date,name) VALUES(?,?)", (holiday_date.isoformat(), name))
                db.commit()
                flash("Company holiday added.", "success")
            except Exception as error:
                db.rollback()
                if "UNIQUE" in str(error).upper():
                    flash("A holiday already exists on that date.", "error")
                else:
                    raise
    rows = db.execute("SELECT * FROM holidays ORDER BY holiday_date").fetchall()
    return render_template("holidays/manage.html", holidays=rows)


@holidays_bp.post("/<int:holiday_id>/edit")
@role_required("admin")
def edit_holiday(holiday_id):
    db=get_db()
    raw=request.form.get("holiday_date","")
    name=request.form.get("name","").strip()
    try:
        holiday_date=date.fromisoformat(raw)
    except ValueError:
        holiday_date=None
    if not holiday_date or not name:
        flash("Enter a valid date and holiday name.","error")
    else:
        try:
            cursor=db.execute("UPDATE holidays SET holiday_date=?,name=? WHERE id=?",(holiday_date.isoformat(),name,holiday_id))
            db.commit()
            flash("Holiday updated." if cursor.rowcount else "Holiday not found.","success" if cursor.rowcount else "error")
        except Exception as error:
            db.rollback()
            if "UNIQUE" in str(error).upper():
                flash("Another holiday already uses that date.","error")
            else:
                raise
    return redirect(url_for("holidays.manage_holidays"))


@holidays_bp.post("/<int:holiday_id>/delete")
@role_required("admin")
def delete_holiday(holiday_id):
    db=get_db()
    cursor=db.execute("DELETE FROM holidays WHERE id=?",(holiday_id,))
    db.commit()
    flash("Holiday deleted." if cursor.rowcount else "Holiday not found.","success" if cursor.rowcount else "error")
    return redirect(url_for("holidays.manage_holidays"))


@holidays_bp.get('/export.csv')
@role_required('admin')
def export_holidays():
    import csv
    import io
    from flask import make_response
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(['Date','Holiday'])
    rows=get_db().execute('SELECT holiday_date,name FROM holidays ORDER BY holiday_date').fetchall()
    for row in rows:
        writer.writerow([row['holiday_date'],row['name']])
    response=make_response(output.getvalue())
    response.headers['Content-Type']='text/csv; charset=utf-8'
    response.headers['Content-Disposition']='attachment; filename=company-holidays.csv'
    return response
