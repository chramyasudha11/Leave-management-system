from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for
from app.auth import role_required
from app.db import get_db

blackouts_bp=Blueprint("blackouts",__name__,url_prefix="/admin/blackouts")


@blackouts_bp.route("/",methods=("GET","POST"))
@role_required("admin")
def manage_blackouts():
    db=get_db()
    if request.method=="POST":
        name=request.form.get("name","").strip()
        try:
            start=date.fromisoformat(request.form.get("start_date",""))
            end=date.fromisoformat(request.form.get("end_date",""))
        except ValueError:
            start=end=None
        if not name or not start or not end or end<start:
            flash("Enter a name and valid date range.","error")
        else:
            db.execute("INSERT INTO leave_blackout_periods(name,start_date,end_date) VALUES(?,?,?)",(name,start.isoformat(),end.isoformat()))
            db.commit()
            flash("Leave blackout period added.","success")
    rows=db.execute("SELECT * FROM leave_blackout_periods ORDER BY start_date").fetchall()
    return render_template("admin/blackouts.html",periods=rows)


@blackouts_bp.post("/<int:period_id>/delete")
@role_required("admin")
def delete_blackout(period_id):
    db=get_db()
    cursor=db.execute("DELETE FROM leave_blackout_periods WHERE id=?",(period_id,))
    db.commit()
    flash("Blackout period deleted." if cursor.rowcount else "Blackout period not found.","success" if cursor.rowcount else "error")
    return redirect(url_for("blackouts.manage_blackouts"))
