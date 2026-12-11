from app import create_app
from app.db import get_db, init_db


def test_audit_filters_and_csv_export(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"audit-filter.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details,created_at) VALUES(1,'leave_request_approved','leave_request',5,'Approved request','2026-01-05 10:00:00')")
        db.execute("INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details,created_at) VALUES(1,'profile_updated','employee',1,'Changed profile','2026-01-06 10:00:00')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.get("/admin/audit?action=leave_request")
    assert b"leave_request_approved" in response.data and b"profile_updated" not in response.data
    export=client.get("/admin/audit.csv?action=leave_request")
    assert b"leave_request_approved" in export.data and b"profile_updated" not in export.data
