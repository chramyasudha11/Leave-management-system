from flask import Blueprint, flash, redirect, render_template, request, url_for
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
    teams=db.execute("SELECT t.*,e.full_name AS manager_name,(SELECT COUNT(*) FROM team_members tm WHERE tm.team_id=t.id) AS member_count FROM teams t JOIN employees e ON e.id=t.manager_id ORDER BY t.name").fetchall()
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
