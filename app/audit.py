from flask import Blueprint, render_template
from app.auth import role_required
from app.db import get_db

audit_bp = Blueprint("audit", __name__, url_prefix="/admin")


def record_event(db, actor_id, action, entity_type, entity_id, details=""):
    db.execute(
        "INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details) VALUES(?,?,?,?,?)",
        (actor_id, action, entity_type, entity_id, details),
    )


@audit_bp.get("/audit")
@role_required("admin")
def audit_history():
    rows = get_db().execute(
        "SELECT a.*, e.full_name AS actor_name FROM audit_logs a "
        "LEFT JOIN employees e ON e.id=a.actor_id ORDER BY a.created_at DESC, a.id DESC LIMIT 250"
    ).fetchall()
    return render_template("admin/audit.html", events=rows)
