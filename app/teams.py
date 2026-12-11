from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

teams_bp=Blueprint("teams",__name__,url_prefix="/admin/teams")


@teams_bp.route("/",methods=("GET","POST"))
@role_required("admin")
def manage_teams():
    db=get_db()
    if request.method=="POST":
        name=request.form.get("name","").strip()
        manager_id=request.form.get("manager_id",type=int)
        manager=db.execute("SELECT id FROM employees WHERE id=? AND role IN ('manager','admin') AND is_active=1",(manager_id,)).fetchone()
        if not name or not manager:
            flash("Enter a team name and choose an active manager.","error")
        else:
            try:
                db.execute("INSERT INTO teams(name,manager_id) VALUES(?,?)",(name,manager_id))
                db.commit()
                flash("Team created.","success")
            except Exception as error:
                db.rollback()
                if "UNIQUE" in str(error).upper():
                    flash("A team with that name already exists.","error")
                else:
                    raise
    teams=db.execute("SELECT t.*,e.full_name AS manager_name,(SELECT COUNT(*) FROM team_members tm WHERE tm.team_id=t.id) AS member_count,COALESCE(p.max_concurrent_leave,0) AS max_concurrent_leave,COALESCE(s.max_wait_days,3) AS max_wait_days FROM teams t JOIN employees e ON e.id=t.manager_id LEFT JOIN team_coverage_policies p ON p.team_id=t.id LEFT JOIN team_approval_sla s ON s.team_id=t.id ORDER BY t.name").fetchall()
    managers=db.execute("SELECT id,full_name FROM employees WHERE role IN ('manager','admin') AND is_active=1 ORDER BY full_name").fetchall()
    employees=db.execute("SELECT id,full_name,email FROM employees WHERE role='employee' AND is_active=1 ORDER BY full_name").fetchall()
    memberships=db.execute("SELECT team_id,employee_id FROM team_members").fetchall()
    team_member_ids={}
    for row in memberships:
        team_member_ids.setdefault(row["team_id"],[]).append(row["employee_id"])
    return render_template("admin/teams.html",teams=teams,managers=managers,employees=employees,team_member_ids=team_member_ids)


@teams_bp.post("/<int:team_id>/members")
@role_required("admin")
def update_members(team_id):
    db=get_db()
    if not db.execute("SELECT id FROM teams WHERE id=?",(team_id,)).fetchone():
        flash("Team not found.","error")
        return redirect(url_for("teams.manage_teams"))
    selected={int(value) for value in request.form.getlist("employee_ids") if value.isdigit()}
    db.execute("DELETE FROM team_members WHERE team_id=?",(team_id,))
    for employee_id in selected:
        db.execute("INSERT OR IGNORE INTO team_members(team_id,employee_id) SELECT ?,id FROM employees WHERE id=? AND role='employee' AND is_active=1",(team_id,employee_id))
    db.commit()
    flash("Team membership updated.","success")
    return redirect(url_for("teams.manage_teams"))


@teams_bp.post("/<int:team_id>/manager")
@role_required("admin")
def reassign_manager(team_id):
    db=get_db()
    manager_id=request.form.get("manager_id",type=int)
    team=db.execute("SELECT id FROM teams WHERE id=?",(team_id,)).fetchone()
    manager=db.execute("SELECT id FROM employees WHERE id=? AND role IN ('manager','admin') AND is_active=1",(manager_id,)).fetchone()
    if not team:
        flash("Team not found.","error")
    elif not manager:
        flash("Choose an active manager or administrator.","error")
    else:
        db.execute("UPDATE teams SET manager_id=? WHERE id=?",(manager_id,team_id))
        db.commit()
        flash("Team manager reassigned.","success")
    return redirect(url_for("teams.manage_teams"))

@teams_bp.post("/<int:team_id>/coverage-policy")
@role_required("admin")
def update_coverage_policy(team_id):
    db = get_db()
    team = db.execute("SELECT id FROM teams WHERE id=?", (team_id,)).fetchone()
    raw_limit = request.form.get("max_concurrent_leave", "").strip()
    if team is None:
        flash("Team not found.", "error")
    elif not raw_limit:
        db.execute("DELETE FROM team_coverage_policies WHERE team_id=?", (team_id,))
        from app.audit import record_event
        record_event(db, session["employee_id"], "team_leave_capacity_removed", "team", team_id, "Capacity limit removed")
        db.commit()
        flash("Team leave capacity limit removed.", "success")
    else:
        try:
            limit = int(raw_limit)
        except ValueError:
            limit = 0
        if limit < 1 or limit > 100:
            flash("Enter a team leave capacity between 1 and 100, or leave it blank for no limit.", "error")
        else:
            db.execute(
                "INSERT INTO team_coverage_policies(team_id,max_concurrent_leave,updated_by,updated_at) "
                "VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(team_id) DO UPDATE SET "
                "max_concurrent_leave=excluded.max_concurrent_leave,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP",
                (team_id, limit, session["employee_id"]),
            )
            from app.audit import record_event
            record_event(db, session["employee_id"], "team_leave_capacity_updated", "team", team_id, "Maximum concurrent leave: " + str(limit))
            db.commit()
            flash("Team leave capacity limit saved.", "success")
    return redirect(url_for("teams.manage_teams"))


@teams_bp.post("/<int:team_id>/approval-sla")
@role_required("admin")
def update_approval_sla(team_id):
    db = get_db()
    team = db.execute("SELECT id FROM teams WHERE id=?", (team_id,)).fetchone()
    raw_days = request.form.get("max_wait_days", "").strip()
    if team is None:
        flash("Team not found.", "error")
    elif not raw_days:
        db.execute("DELETE FROM team_approval_sla WHERE team_id=?", (team_id,))
        from app.audit import record_event
        record_event(db, session["employee_id"], "team_approval_sla_removed", "team", team_id, "Using default three-day escalation target")
        db.commit()
        flash("Team approval target reset to the three-day default.", "success")
    else:
        try:
            days = int(raw_days)
        except ValueError:
            days = 0
        if days < 1 or days > 30:
            flash("Set an approval response target between 1 and 30 days, or leave it blank for the default.", "error")
        else:
            db.execute(
                "INSERT INTO team_approval_sla(team_id,max_wait_days,updated_by,updated_at) VALUES(?,?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(team_id) DO UPDATE SET max_wait_days=excluded.max_wait_days,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP",
                (team_id, days, session["employee_id"]),
            )
            from app.audit import record_event
            record_event(db, session["employee_id"], "team_approval_sla_updated", "team", team_id, "Escalation after " + str(days) + " days")
            db.commit()
            flash("Team approval response target saved.", "success")
    return redirect(url_for("teams.manage_teams"))
