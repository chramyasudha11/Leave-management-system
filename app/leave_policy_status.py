from flask import Blueprint, flash, redirect, url_for
from app.auth import role_required
from app.db import get_db

leave_policy_status_bp=Blueprint("leave_policy_status",__name__)


@leave_policy_status_bp.post("/leave-types/<int:type_id>/toggle")
@role_required("admin")
def toggle_leave_type(type_id):
    db=get_db()
    row=db.execute("SELECT id,is_active FROM leave_types WHERE id=?",(type_id,)).fetchone()
    if row is None:
        flash("Leave policy not found.","error")
    else:
        db.execute("UPDATE leave_types SET is_active=? WHERE id=?",(0 if row["is_active"] else 1,type_id))
        db.commit()
        flash("Leave policy status updated.","success")
    return redirect(url_for("leaves.manage_leave_types"))
