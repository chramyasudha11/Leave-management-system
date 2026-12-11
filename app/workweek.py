from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.auth import role_required
from app.db import get_db

workweek_bp = Blueprint("workweek", __name__, url_prefix="/admin/workweek")
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def get_working_weekdays():
    rows = get_db().execute("SELECT weekday FROM company_working_days ORDER BY weekday").fetchall()
    if not rows:
        return set(range(5))
    return {row["weekday"] for row in rows}


@workweek_bp.route("/", methods=("GET", "POST"))
@role_required("admin")
def manage_workweek():
    db = get_db()
    if request.method == "POST":
        selected = set()
        for raw in request.form.getlist("weekdays"):
            try:
                day = int(raw)
            except ValueError:
                continue
            if 0 <= day <= 6:
                selected.add(day)
        if not selected:
            flash("Select at least one working day.", "error")
        else:
            db.execute("DELETE FROM company_working_days")
            db.executemany(
                "INSERT INTO company_working_days(weekday,updated_by,updated_at) VALUES(?,?,CURRENT_TIMESTAMP)",
                [(day, session["employee_id"]) for day in sorted(selected)],
            )
            from app.audit import record_event
            record_event(
                db, session["employee_id"], "company_workweek_updated",
                "company_workweek", None,
                "Working weekdays: " + ", ".join(WEEKDAYS[day] for day in sorted(selected)),
            )
            db.commit()
            flash("Company working days updated. New and edited leave requests will use this schedule.", "success")
            return redirect(url_for("workweek.manage_workweek"))
    return render_template(
        "admin/workweek.html",
        weekdays=WEEKDAYS,
        working_weekdays=get_working_weekdays(),
    )
