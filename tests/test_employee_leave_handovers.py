from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "handovers.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','x','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Asha','asha@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Bala','bala@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Chetan','chetan@example.com','x')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Operations',1)")
        db.executemany("INSERT INTO team_members(team_id,employee_id) VALUES(1,?)", [(2,), (3,)])
        start = (date.today() + timedelta(days=20)).isoformat()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,?,?,2,'Family leave','pending')",
            (start, start),
        )
        db.commit()
    return app


def login(client, employee_id, name):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role="employee", full_name=name)


def test_employee_assigns_teammate_and_backup_accepts_handover(tmp_path):
    app = setup_app(tmp_path)
    owner = app.test_client()
    login(owner, 2, "Asha")
    response = owner.post(
        "/leaves/1/handover",
        data={"backup_employee_id": "3", "notes": "Please monitor the weekly operations report."},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Bala" in response.data
    backup = app.test_client()
    login(backup, 3, "Bala")
    inbox = backup.get("/my-handovers")
    assert inbox.status_code == 200
    assert b"weekly operations report" in inbox.data
    decision = backup.post(
        "/my-handovers/1/respond",
        data={"decision": "accepted", "response_note": "I will cover the report."},
        follow_redirects=True,
    )
    assert decision.status_code == 200
    with app.app_context():
        row = get_db().execute("SELECT status,response_note FROM leave_request_handovers WHERE id=1").fetchone()
        assert row["status"] == "accepted"
        assert row["response_note"] == "I will cover the report."
        assert get_db().execute(
            "SELECT COUNT(*) FROM notifications WHERE employee_id=2 AND title='Leave handover accepted'"
        ).fetchone()[0] == 1


def test_employee_cannot_assign_backup_outside_their_team(tmp_path):
    app = setup_app(tmp_path)
    owner = app.test_client()
    login(owner, 2, "Asha")
    response = owner.post(
        "/leaves/1/handover",
        data={"backup_employee_id": "4", "notes": "Please cover the service desk."},
        follow_redirects=True,
    )
    assert b"active colleague in one of your teams" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_request_handovers").fetchone()[0] == 0


def test_only_assigned_backup_can_respond_and_only_once(tmp_path):
    app = setup_app(tmp_path)
    owner = app.test_client()
    login(owner, 2, "Asha")
    owner.post(
        "/leaves/1/handover",
        data={"backup_employee_id": "3", "notes": "Please handle the deployment checklist."},
    )
    outsider = app.test_client()
    login(outsider, 4, "Chetan")
    forbidden = outsider.post("/my-handovers/1/respond", data={"decision": "accepted"})
    assert forbidden.status_code == 302
    backup = app.test_client()
    login(backup, 3, "Bala")
    accepted = backup.post("/my-handovers/1/respond", data={"decision": "declined", "response_note": "Unavailable"})
    assert accepted.status_code == 302
    again = backup.post("/my-handovers/1/respond", data={"decision": "accepted"})
    assert again.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_request_handovers WHERE id=1").fetchone()[0] == "declined"


def test_handover_cannot_be_created_for_past_or_decided_leave(tmp_path):
    app = setup_app(tmp_path)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE leave_requests SET start_date='2020-01-01',status='approved' WHERE id=1")
        db.commit()
    owner = app.test_client()
    login(owner, 2, "Asha")
    response = owner.post(
        "/leaves/1/handover",
        data={"backup_employee_id": "3", "notes": "Please monitor the support queue."},
        follow_redirects=True,
    )
    assert b"only be arranged for future pending or approved leave" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_request_handovers").fetchone()[0] == 0
