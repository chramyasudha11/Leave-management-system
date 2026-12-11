from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def build_app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "queue.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','x','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Asha Rao','asha@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Bala Das','bala@example.com','x')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team A',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,3)")
        start = (date.today() + timedelta(days=20)).isoformat()
        for employee_id, reason, created in [
            (2, "Changed travel plan", "2026-12-01 10:00:00"),
            (3, "Family schedule", "2026-12-03 10:00:00"),
        ]:
            cursor = db.execute(
                "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(?,1,?,?,1,'Original','approved')",
                (employee_id, start, start),
            )
            db.execute(
                "INSERT INTO leave_cancellation_requests(leave_request_id,employee_id,reason,created_at) VALUES(?,?,?,?)",
                (cursor.lastrowid, employee_id, reason, created),
            )
        db.commit()
    return app


def test_manager_can_search_cancellation_queue_and_keep_filter_state(tmp_path):
    app = build_app(tmp_path)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = client.get("/cancellation-approvals?q=Asha")
    assert response.status_code == 200
    assert b"Asha Rao" in response.data
    assert b"Bala Das" not in response.data
    assert b"value=\"Asha\"" in response.data


def test_cancellation_queue_date_filter_and_sort_are_applied(tmp_path):
    app = build_app(tmp_path)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = client.get("/cancellation-approvals?from_date=2026-12-02&sort=newest")
    assert response.status_code == 200
    assert b"Bala Das" in response.data
    assert b"Asha Rao" not in response.data


def test_cancellation_queue_does_not_expose_another_team(tmp_path):
    app = build_app(tmp_path)
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Other Manager','other@example.com','x','manager')")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Other Team',4)")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Chetan','chetan@example.com','x')")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(2,5)")
        db.commit()
        start = (date.today() + timedelta(days=20)).isoformat()
        cursor = db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(5,1,?,?,1,'Original','approved')",
            (start, start),
        )
        db.execute("INSERT INTO leave_cancellation_requests(leave_request_id,employee_id,reason) VALUES(?,?,?)", (cursor.lastrowid,5,"Private request"))
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = client.get("/cancellation-approvals")
    assert response.status_code == 200
    assert b"Chetan" not in response.data
