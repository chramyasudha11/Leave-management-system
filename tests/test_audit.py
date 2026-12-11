from datetime import date, timedelta
from app import create_app
from app.db import get_db, init_db


def test_leave_request_creates_audit_event(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "audit.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','audit@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(1,1,1)")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["full_name"] = "Employee"
        session["role"] = "employee"
    start = date.today() + timedelta(days=10)
    while start.weekday() >= 5:
        start += timedelta(days=1)
    response = client.post("/leaves/request", data={"leave_type_id":"1","start_date":start.isoformat(),"end_date":start.isoformat(),"reason":"Audit test"})
    assert response.status_code == 302
    with app.app_context():
        event = get_db().execute("SELECT action,entity_type FROM audit_logs").fetchone()
        assert event["action"] == "leave_request_submitted"
        assert event["entity_type"] == "leave_request"


def test_audit_history_is_admin_only(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "audit-role.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','user@example.com','hash')")
        get_db().commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "employee"
    response = client.get("/admin/audit", follow_redirects=True)
    assert b"do not have permission" in response.data
