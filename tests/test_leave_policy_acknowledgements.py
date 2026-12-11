from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "policy-ack.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','x','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Asha','asha@example.com','x')")
        db.execute("INSERT INTO leave_types(name,annual_days,description) VALUES('Annual',20,'Initial annual leave policy')")
        db.execute("INSERT INTO leave_type_limits(leave_type_id,min_days,max_days) VALUES(1,1,10)")
        db.execute("INSERT INTO leave_type_request_rules(leave_type_id,minimum_notice_days,maximum_advance_days) VALUES(1,0,3650)")
        db.commit()
    return app


def login(client, employee_id, role):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role=role, full_name="Asha")


def submit_request(client, start_offset=15):
    start_date = date.today() + timedelta(days=start_offset)
    while start_date.weekday() >= 5:
        start_date += timedelta(days=1)
    start = start_date.isoformat()
    return client.post(
        "/leaves/request",
        data={
            "leave_type_id": "1",
            "start_date": start,
            "end_date": start,
            "reason": "Annual leave for personal commitments",
        },
        follow_redirects=True,
    )


def test_employee_must_acknowledge_policy_before_requesting_leave(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2, "employee")
    response = submit_request(client)
    assert b"acknowledge the current leave policy" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 0
    page = client.get("/leaves")
    assert b"Initial annual leave policy" in page.data
    assert b"I have read and acknowledge" in page.data


def test_acknowledgement_allows_submission_and_is_recorded(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2, "employee")
    ack = client.post("/leave-types/1/acknowledge", follow_redirects=True)
    assert b"policy acknowledged" in ack.data
    response = submit_request(client)
    assert b"submitted for approval" in response.data
    with app.app_context():
        row = get_db().execute(
            "SELECT policy_version FROM leave_policy_acknowledgements WHERE employee_id=2 AND leave_type_id=1"
        ).fetchone()
        assert row["policy_version"] == 1
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 1


def test_policy_revision_requires_a_new_acknowledgement(tmp_path):
    app = setup_app(tmp_path)
    employee = app.test_client()
    login(employee, 2, "employee")
    employee.post("/leave-types/1/acknowledge")
    admin = app.test_client()
    login(admin, 1, "admin")
    update = admin.post(
        "/leave-types/1/edit",
        data={
            "name": "Annual",
            "description": "Updated annual leave policy",
            "annual_days": "20",
            "min_days": "1",
            "max_days": "10",
            "minimum_notice_days": "0",
            "maximum_advance_days": "3650",
        },
    )
    assert update.status_code == 302
    with app.app_context():
        assert get_db().execute("SELECT policy_version FROM leave_types WHERE id=1").fetchone()[0] == 2
    response = submit_request(employee, 20)
    assert b"acknowledge the current leave policy" in response.data
    employee.post("/leave-types/1/acknowledge")
    accepted = submit_request(employee, 25)
    assert b"submitted for approval" in accepted.data
    with app.app_context():
        versions = get_db().execute(
            "SELECT policy_version FROM leave_policy_acknowledgements WHERE employee_id=2 AND leave_type_id=1 ORDER BY policy_version"
        ).fetchall()
        assert [row["policy_version"] for row in versions] == [1, 2]


def test_acknowledgement_cannot_be_recorded_for_archived_policy(tmp_path):
    app = setup_app(tmp_path)
    with app.app_context():
        get_db().execute("UPDATE leave_types SET is_active=0 WHERE id=1")
        get_db().commit()
    client = app.test_client()
    login(client, 2, "employee")
    response = client.post("/leave-types/1/acknowledge", follow_redirects=True)
    assert b"policy is unavailable" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_policy_acknowledgements").fetchone()[0] == 0
