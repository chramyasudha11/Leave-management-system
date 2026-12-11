import csv
import io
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
    search=request.args.get("q","").strip()[:100]
    year=request.args.get("year","").strip()
    clauses=[]
    params=[]
    if search:
        clauses.append("name LIKE ?")
        params.append("%"+search+"%")
    if year.isdigit() and len(year)==4:
        clauses.append("substr(holiday_date,1,4)=?")
        params.append(year)
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    total=db.execute("SELECT COUNT(*) FROM holidays"+where,params).fetchone()[0]
    per_page=20
    pages=max(1,(total+per_page-1)//per_page)
    page=max(1,min(request.args.get("page",1,type=int),pages))
    rows=db.execute("SELECT * FROM holidays"+where+" ORDER BY holiday_date LIMIT ? OFFSET ?",params+[per_page,(page-1)*per_page]).fetchall()
    return render_template("holidays/manage.html",holidays=rows,total=total,page=page,pages=pages,search=search,year=year)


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
    search=request.args.get("q","").strip()[:100]
    year=request.args.get("year","").strip()
    clauses=[]
    params=[]
    if search:
        clauses.append("name LIKE ?")
        params.append("%"+search+"%")
    if year.isdigit() and len(year)==4:
        clauses.append("substr(holiday_date,1,4)=?")
        params.append(year)
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    rows=get_db().execute("SELECT holiday_date,name FROM holidays"+where+" ORDER BY holiday_date",params).fetchall()
    for row in rows:
        name = str(row['name'] or "")
        if name.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            name = "'" + name
        writer.writerow([row['holiday_date'],name])
    response=make_response(output.getvalue())
    response.headers['Content-Type']='text/csv; charset=utf-8'
    response.headers['Content-Disposition']='attachment; filename=company-holidays.csv'
    return response



@holidays_bp.post("/import.csv")
@role_required("admin")
def import_holidays():
    upload=request.files.get("holiday_file")
    if not upload or not upload.filename.lower().endswith(".csv"):
        flash("Choose a CSV file to import.","error")
        return redirect(url_for("holidays.manage_holidays"))
    raw=upload.stream.read(1024*1024+1)
    if len(raw)>1024*1024:
        flash("The CSV file must be no larger than 1 MB.","error")
        return redirect(url_for("holidays.manage_holidays"))
    try:
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not reader.fieldnames or not {"holiday_date","name"}.issubset(set(reader.fieldnames)):
            raise ValueError("CSV must contain holiday_date and name columns.")
        records=[]
        seen=set()
        for row in reader:
            if len(records)>=500:
                raise ValueError("A single import can contain at most 500 holidays.")
            holiday=date.fromisoformat((row.get("holiday_date") or "").strip())
            name=(row.get("name") or "").strip()
            if not name or holiday.isoformat() in seen:
                raise ValueError("Each row needs a unique date and a holiday name.")
            seen.add(holiday.isoformat())
            records.append((holiday.isoformat(),name))
        if not records:
            raise ValueError("The CSV contains no holiday rows.")
        db=get_db()
        db.executemany("INSERT INTO holidays(holiday_date,name) VALUES(?,?)",records)
        db.commit()
        flash(str(len(records))+" company holidays imported.","success")
    except (UnicodeDecodeError,ValueError,csv.Error) as error:
        get_db().rollback()
        flash("Import cancelled: "+str(error),"error")
    except Exception as error:
        get_db().rollback()
        if "UNIQUE" in str(error).upper():
            flash("Import cancelled because one or more dates already exist.","error")
        else:
            raise
    return redirect(url_for("holidays.manage_holidays"))
