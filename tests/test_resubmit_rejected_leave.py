from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "resubmit.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','x','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Asha','asha@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Bala','bala@example.com','x')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(2,1,1)")
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,'2026-01-05','2026-01-06',2,'Original family reason','rejected')"
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(3,1,'2026-01-05','2026-01-06',2,'Another employee reason','rejected')"
        )
        db.commit()
    return app


def login(client, employee_id):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role="employee", full_name="Asha")


def test_employee_can_open_and_resubmit_own_rejected_request(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2)
    page = client.get("/leaves?resubmit=1")
    assert page.status_code == 200
    assert b"Resubmit rejected request #1" in page.data
    start = (date.today() + timedelta(days=14)).isoformat()
    response = client.post(
        "/leaves/request",
        data={
            "source_request_id": "1",
            "leave_type_id": "1",
            "start_date": start,
            "end_date": start,
            "reason": "Updated dates and supporting details",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        original = get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()
        new = get_db().execute("SELECT status,resubmitted_from_id,reason FROM leave_requests WHERE id=3").fetchone()
        assert original["status"] == "rejected"
        assert new["status"] == "pending"
        assert new["resubmitted_from_id"] == 1
        assert new["reason"] == "Updated dates and supporting details"


def test_employee_cannot_resubmit_another_employees_rejected_request(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2)
    start = (date.today() + timedelta(days=14)).isoformat()
    response = client.post(
        "/leaves/request",
        data={
            "source_request_id": "2",
            "leave_type_id": "1",
            "start_date": start,
            "end_date": start,
            "reason": "Attempted cross-account resubmission",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"original rejected request is not available" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests WHERE employee_id=2").fetchone()[0] == 1


def test_non_rejected_request_cannot_be_used_as_resubmission_source(tmp_path):
    app = setup_app(tmp_path)
    with app.app_context():
        get_db().execute("UPDATE leave_requests SET status='approved' WHERE id=1")
        get_db().commit()
    client = app.test_client()
    login(client, 2)
    start = (date.today() + timedelta(days=14)).isoformat()
    response = client.post(
        "/leaves/request",
        data={
            "source_request_id": "1",
            "leave_type_id": "1",
            "start_date": start,
            "end_date": start,
            "reason": "Try to reuse an approved request",
        },
        follow_redirects=True,
    )
    assert b"original rejected request is not available" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests WHERE employee_id=2").fetchone()[0] == 1
