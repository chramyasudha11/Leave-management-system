from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path, threshold):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "sla.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','x','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','x','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','x')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Operations',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,3)")
        if threshold is not None:
            db.execute("INSERT INTO team_approval_sla(team_id,max_wait_days,updated_by) VALUES(1,?,2)", (threshold,))
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status,created_at) "
            "VALUES(3,1,'2099-08-10','2099-08-11',2,'Annual leave','pending',datetime('now','-2 days'))"
        )
        db.commit()
    return app


def login(client, employee_id, role):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role=role)


def test_team_can_escalate_after_its_shorter_response_target(tmp_path):
    app = setup_app(tmp_path, 1)
    client = app.test_client()
    login(client, 1, "manager")
    response = client.post("/approvals/1/escalate", follow_redirects=True)
    assert response.status_code == 200
    assert b"escalated to administrators" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_escalations").fetchone()[0] == 1


def test_team_cannot_escalate_before_its_longer_response_target(tmp_path):
    app = setup_app(tmp_path, 5)
    client = app.test_client()
    login(client, 1, "manager")
    response = client.post("/approvals/1/escalate", follow_redirects=True)
    assert response.status_code == 200
    assert b"can be escalated after 5 days" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_escalations").fetchone()[0] == 0


def test_admin_can_update_team_approval_target(tmp_path):
    app = setup_app(tmp_path, None)
    client = app.test_client()
    login(client, 2, "admin")
    response = client.post("/admin/teams/1/approval-sla", data={"max_wait_days": "4"})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT max_wait_days FROM team_approval_sla WHERE team_id=1").fetchone()[0] == 4
