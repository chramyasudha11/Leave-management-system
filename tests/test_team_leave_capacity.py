from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "capacity.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','x','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Requester','requester@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Colleague','colleague@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','x','admin')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Support',1)")
        db.executemany("INSERT INTO team_members(team_id,employee_id) VALUES(1,?)", [(2,), (3,)])
        db.execute("INSERT INTO team_coverage_policies(team_id,max_concurrent_leave,updated_by) VALUES(1,1,4)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-07-10','2099-07-12',3,'Request','pending')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(3,1,'2099-07-11','2099-07-13',3,'Existing approved','approved')")
        db.commit()
    return app


def login(client, employee_id, role):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role=role)


def test_approval_is_blocked_when_team_capacity_is_full(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 1, "manager")
    response = client.post("/approvals/1", data={"decision": "approved"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"would exceed the leave capacity" in response.data
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()["status"] == "pending"


def test_approval_succeeds_when_capacity_allows_another_absence(tmp_path):
    app = setup_app(tmp_path)
    with app.app_context():
        get_db().execute("UPDATE team_coverage_policies SET max_concurrent_leave=2 WHERE team_id=1")
        get_db().commit()
    client = app.test_client()
    login(client, 1, "manager")
    response = client.post("/approvals/1", data={"decision": "approved"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()["status"] == "approved"


def test_admin_can_set_and_remove_team_capacity_policy(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 4, "admin")
    response = client.post("/admin/teams/1/coverage-policy", data={"max_concurrent_leave": "3"})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT max_concurrent_leave FROM team_coverage_policies WHERE team_id=1").fetchone()[0] == 3
    client.post("/admin/teams/1/coverage-policy", data={"max_concurrent_leave": ""})
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM team_coverage_policies WHERE team_id=1").fetchone()[0] == 0
