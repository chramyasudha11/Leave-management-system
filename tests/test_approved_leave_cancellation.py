from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def seed_approved_leave(app):
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team A',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        start = (date.today() + timedelta(days=10)).isoformat()
        end = (date.today() + timedelta(days=11)).isoformat()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,?,?,2,'Family event','approved')",
            (start, end),
        )
        db.commit()


def test_employee_can_request_cancellation_and_manager_can_approve(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "cancellation.db"),
    })
    seed_approved_leave(app)
    employee = app.test_client()
    with employee.session_transaction() as session:
        session.update(employee_id=2, role="employee", full_name="Employee")
    response = employee.post(
        "/leaves/1/cancellation-request",
        data={"reason": "Travel plans have changed"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"sent for approval" in response.data

    manager = app.test_client()
    with manager.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    queue = manager.get("/cancellation-approvals")
    assert queue.status_code == 200
    assert b"Travel plans have changed" in queue.data
    decision = manager.post(
        "/cancellation-approvals/1",
        data={"decision": "approved", "reviewer_comment": "Approved"},
        follow_redirects=True,
    )
    assert decision.status_code == 200
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT status FROM leave_requests WHERE id=1").fetchone()["status"] == "cancelled"
        assert db.execute("SELECT status FROM leave_cancellation_requests WHERE id=1").fetchone()["status"] == "approved"


def test_employee_cannot_cancel_another_employees_approved_leave(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "ownership.db"),
    })
    seed_approved_leave(app)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = client.post("/leaves/1/cancellation-request", data={"reason": "Please cancel this leave"})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_cancellation_requests").fetchone()[0] == 0


def test_manager_cannot_review_cancellation_for_unassigned_employee(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "review-scope.db"),
    })
    seed_approved_leave(app)
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO leave_cancellation_requests(leave_request_id,employee_id,reason) VALUES(1,2,'Schedule changed')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Other Manager','other@example.com','hash','manager')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=3, role="manager")
    response = client.post("/cancellation-approvals/1", data={"decision": "approved"})
    assert response.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()["status"] == "approved"
