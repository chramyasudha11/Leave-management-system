import csv
import io
from flask import Blueprint, make_response, render_template, request
from app.auth import role_required
from app.db import get_db

audit_bp = Blueprint("audit", __name__, url_prefix="/admin")


def filtered_events():
    actor=request.args.get("actor","").strip()
    action=request.args.get("action","").strip()
    start=request.args.get("start_date","").strip()
    end=request.args.get("end_date","").strip()
    clauses=[]
    params=[]
    if actor:
        clauses.append("e.full_name LIKE ?")
        params.append("%"+actor+"%")
    if action:
        clauses.append("a.action LIKE ?")
        params.append("%"+action+"%")
    if start:
        clauses.append("date(a.created_at)>=date(?)")
        params.append(start)
    if end:
        clauses.append("date(a.created_at)<=date(?)")
        params.append(end)
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    return get_db().execute(
        "SELECT a.*,e.full_name AS actor_name FROM audit_logs a LEFT JOIN employees e ON e.id=a.actor_id"+
        where+" ORDER BY a.created_at DESC,a.id DESC LIMIT 1000",params
    ).fetchall()


def record_event(db, actor_id, action, entity_type, entity_id, details=""):
    db.execute(
        "INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details) VALUES(?,?,?,?,?)",
        (actor_id, action, entity_type, entity_id, details),
    )


@audit_bp.get("/audit")
@role_required("admin")
def audit_history():
    return render_template("admin/audit.html",events=filtered_events())


@audit_bp.get("/audit.csv")
@role_required("admin")
def export_audit_history():
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["Time","Actor","Action","Entity type","Entity ID","Details"])
    for event in filtered_events():
        writer.writerow([event["created_at"],event["actor_name"] or "System",event["action"],event["entity_type"],event["entity_id"],event["details"]])
    response=make_response(output.getvalue())
    response.headers["Content-Type"]="text/csv; charset=utf-8"
    response.headers["Content-Disposition"]="attachment; filename=audit-history.csv"
    return response
