from app import create_app
from app.db import get_db, init_db


def test_employee_history_displays_ordered_leave_audit_events(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "timeline.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','hash','manager')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(1,1,'2099-07-10','2099-07-11',2,'Family travel','approved')"
        )
        db.execute(
            "INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details,created_at) "
            "VALUES(1,'leave_request_submitted','leave_request',1,'Submitted by employee','2098-01-01 09:00:00')"
        )
        db.execute(
            "INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details,created_at) "
            "VALUES(2,'leave_request_approved','leave_request',1,'Approved by manager','2098-01-02 09:00:00')"
        )
        db.execute(
            "INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details) "
            "VALUES(2,'profile_updated','employee',1,'Unrelated event must not appear')"
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    response = client.get("/leaves/1/history")
    assert response.status_code == 200
    assert b"Activity timeline" in response.data
    assert b"Submitted by employee" in response.data
    assert b"Approved by manager" in response.data
    assert b"Unrelated event must not appear" not in response.data
    assert response.data.index(b"Submitted by employee") < response.data.index(b"Approved by manager")
