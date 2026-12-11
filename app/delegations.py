from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

delegations_bp=Blueprint("delegations",__name__,url_prefix="/approvals")


@delegations_bp.route("/delegation",methods=("GET","POST"))
@role_required("manager")
def manage_delegation():
    db=get_db()
    if request.method=="POST":
        delegate_id=request.form.get("delegate_id",type=int)
        try:
            starts=date.fromisoformat(request.form.get("starts_on",""))
            ends=date.fromisoformat(request.form.get("ends_on",""))
        except ValueError:
            starts=ends=None
        delegate=db.execute("SELECT id FROM employees WHERE id=? AND is_active=1 AND role IN ('manager','employee')",(delegate_id,)).fetchone()
        if not delegate or delegate_id==session["employee_id"] or not starts or not ends or ends<starts:
            flash("Choose an active colleague and a valid delegation period.","error")
        else:
            db.execute("INSERT OR IGNORE INTO approval_delegations(manager_id,delegate_id,starts_on,ends_on) VALUES(?,?,?,?)",(session["employee_id"],delegate_id,starts.isoformat(),ends.isoformat()))
            db.commit()
            flash("Approval delegation saved.","success")
    colleagues=db.execute("SELECT id,full_name FROM employees WHERE id<>? AND is_active=1 AND role IN ('manager','employee') ORDER BY full_name",(session["employee_id"],)).fetchall()
    delegations=db.execute("SELECT d.*,e.full_name AS delegate_name FROM approval_delegations d JOIN employees e ON e.id=d.delegate_id WHERE d.manager_id=? ORDER BY d.starts_on DESC",(session["employee_id"],)).fetchall()
    return render_template("approvals/delegation.html",colleagues=colleagues,delegations=delegations)
