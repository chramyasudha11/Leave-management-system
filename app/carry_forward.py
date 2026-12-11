from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

carry_forward_bp = Blueprint("carry_forward", __name__, url_prefix="/admin/leave-balances/carry-forward")


def _preview(source_year, cap):
    db = get_db()
    rows = db.execute(
        "SELECT e.id AS employee_id,e.full_name,e.email,lt.id AS leave_type_id,lt.name AS leave_type,"
        "lt.annual_days+COALESCE((SELECT SUM(a.adjustment_days) FROM leave_balance_adjustments a "
        "WHERE a.employee_id=e.id AND a.leave_type_id=lt.id AND a.balance_year=?),0) AS entitlement,"
        "COALESCE((SELECT SUM(l.total_days) FROM leave_requests l WHERE l.employee_id=e.id "
        "AND l.leave_type_id=lt.id AND l.status='approved' AND substr(l.start_date,1,4)=?),0) AS used_days,"
        "COALESCE((SELECT SUM(l.total_days) FROM leave_requests l WHERE l.employee_id=e.id "
        "AND l.leave_type_id=lt.id AND l.status='pending' AND substr(l.start_date,1,4)=?),0) AS pending_days "
        "FROM employees e CROSS JOIN leave_types lt WHERE e.is_active=1 AND lt.is_active=1 "
        "ORDER BY e.full_name,lt.name",
        (source_year, str(source_year), str(source_year)),
    ).fetchall()
    result = []
    for row in rows:
        available = max(0, row["entitlement"] - row["used_days"] - row["pending_days"])
        amount = min(cap, available)
        if amount > 0:
            result.append({
                "employee_id": row["employee_id"], "full_name": row["full_name"],
                "email": row["email"], "leave_type_id": row["leave_type_id"],
                "leave_type": row["leave_type"], "entitlement": row["entitlement"],
                "used_days": row["used_days"], "pending_days": row["pending_days"],
                "available": available, "carry_forward": amount,
            })
    return result


@carry_forward_bp.get("/")
@role_required("admin")
def preview_carry_forward():
    source_year = request.args.get("source_year", date.today().year - 1, type=int)
    cap = request.args.get("cap", 5, type=int)
    if source_year < 2000 or source_year > 2099:
        source_year = date.today().year - 1
    if cap < 0 or cap > 365:
        cap = 5
    db = get_db()
    existing = db.execute(
        "SELECT id,created_at,carry_forward_cap FROM leave_carry_forward_runs WHERE source_year=? AND target_year=?",
        (source_year, source_year + 1),
    ).fetchone()
    rows = [] if existing else _preview(source_year, cap)
    return render_template(
        "admin/carry_forward.html", source_year=source_year, target_year=source_year + 1,
        cap=cap, rows=rows, existing=existing,
        total_days=sum(row["carry_forward"] for row in rows),
        employee_count=len({row["employee_id"] for row in rows}),
    )


@carry_forward_bp.post("/")
@role_required("admin")
def execute_carry_forward():
    source_year = request.form.get("source_year", type=int)
    cap = request.form.get("cap", type=int)
    if source_year is None or source_year < 2000 or source_year > 2099 or cap is None or cap < 0 or cap > 365:
        flash("Choose a valid source year and carry-forward cap.", "error")
        return redirect(url_for("carry_forward.preview_carry_forward"))
    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO leave_carry_forward_runs(source_year,target_year,carry_forward_cap,created_by) VALUES(?,?,?,?)",
            (source_year, source_year + 1, cap, session["employee_id"]),
        )
        rows = _preview(source_year, cap)
        for row in rows:
            db.execute(
                "INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) "
                "VALUES(?,?,?,?,?,?)",
                (row["employee_id"], row["leave_type_id"], source_year + 1,
                 row["carry_forward"], "Carry-forward from " + str(source_year), session["employee_id"]),
            )
        from app.audit import record_event
        record_event(
            db, session["employee_id"], "leave_carry_forward_completed",
            "leave_carry_forward_run", cursor.lastrowid,
            str(len(rows)) + " employee/leave-type balances; " +
            str(sum(row["carry_forward"] for row in rows)) + " days transferred",
        )
        db.commit()
        flash(
            "Carry-forward completed: " + str(len(rows)) + " balances and " +
            str(sum(row["carry_forward"] for row in rows)) + " days transferred.",
            "success",
        )
    except Exception as error:
        db.rollback()
        if "UNIQUE" in str(error).upper():
            flash("Carry-forward for this year has already been completed.", "warning")
        else:
            raise
    return redirect(url_for("carry_forward.preview_carry_forward", source_year=source_year, cap=cap))
