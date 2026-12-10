from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, url_for
from app.auth import role_required
from app.db import get_db

targeted_blackouts_bp = Blueprint("targeted_blackouts", __name__, url_prefix="/admin/blackout-rules")


@targeted_blackouts_bp.route("/", methods=("GET", "POST"))
@role_required("admin")
def manage_rules():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        raw_start = request.form.get("start_date", "")
        raw_end = request.form.get("end_date", "")
        leave_type_id = request.form.get("leave_type_id", type=int)
        team_id = request.form.get("team_id", type=int)
        try:
            start = date.fromisoformat(raw_start)
            end = date.fromisoformat(raw_end)
        except ValueError:
            start = end = None
        leave_type = db.execute(
            "SELECT id FROM leave_types WHERE id=? AND is_active=1", (leave_type_id,)
        ).fetchone() if leave_type_id else None
        team = db.execute("SELECT id FROM teams WHERE id=?", (team_id,)).fetchone() if team_id else None
        invalid_scope = (leave_type_id is not None and leave_type is None) or (team_id is not None and team is None)
        if not name or len(name) > 100 or not start or not end or end < start or invalid_scope:
            flash("Enter a name, valid date range and active scope selections.", "error")
        else:
            db.execute(
                "INSERT INTO leave_blackout_rules(name,start_date,end_date,leave_type_id,team_id,created_by) "
                "VALUES(?,?,?,?,?,?)",
                (name, start.isoformat(), end.isoformat(), leave_type_id, team_id,
                 request.environ.get("leave_admin_id")),
            )
            db.execute(
                "UPDATE leave_blackout_rules SET created_by=? WHERE id=last_insert_rowid()",
                (__import__("flask").session["employee_id"],),
            )
            from app.audit import record_event
            record_event(
                db, __import__("flask").session["employee_id"], "targeted_blackout_created",
                "leave_blackout_rule", db.execute("SELECT last_insert_rowid()").fetchone()[0],
                name + ": " + start.isoformat() + " to " + end.isoformat(),
            )
            db.commit()
            flash("Targeted blackout rule created.", "success")
    rows = db.execute(
        "SELECT r.*,lt.name AS leave_type, t.name AS team_name "
        "FROM leave_blackout_rules r LEFT JOIN leave_types lt ON lt.id=r.leave_type_id "
        "LEFT JOIN teams t ON t.id=r.team_id ORDER BY r.start_date,r.id"
    ).fetchall()
    leave_types = db.execute("SELECT id,name FROM leave_types WHERE is_active=1 ORDER BY name").fetchall()
    teams = db.execute("SELECT id,name FROM teams ORDER BY name").fetchall()
    return render_template("admin/blackout_rules.html", rules=rows, leave_types=leave_types, teams=teams)


@targeted_blackouts_bp.post("/<int:rule_id>/delete")
@role_required("admin")
def delete_rule(rule_id):
    db = get_db()
    row = db.execute("SELECT name FROM leave_blackout_rules WHERE id=?", (rule_id,)).fetchone()
    if row is None:
        flash("Blackout rule not found.", "warning")
    else:
        db.execute("DELETE FROM leave_blackout_rules WHERE id=?", (rule_id,))
        from app.audit import record_event
        record_event(db, __import__("flask").session["employee_id"], "targeted_blackout_deleted",
                     "leave_blackout_rule", rule_id, row["name"])
        db.commit()
        flash("Targeted blackout rule deleted.", "success")
    return redirect(url_for("targeted_blackouts.manage_rules"))
