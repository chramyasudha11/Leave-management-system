from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def setup_policy_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "notice-policy.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_type_request_rules(leave_type_id,minimum_notice_days,maximum_advance_days) VALUES(1,5,30)"
        )
        db.execute("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(1,1,1)")
        db.commit()
    return app


def test_leave_request_enforces_minimum_notice_and_maximum_advance(tmp_path):
    app = setup_policy_app(tmp_path)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee", full_name="Worker")
    too_soon = (date.today() + timedelta(days=3)).isoformat()
    response = client.post(
        "/leaves/request",
        data={"leave_type_id": "1", "start_date": too_soon, "end_date": too_soon, "reason": "Personal appointment"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"requires at least 5 calendar days" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 0

    too_far = (date.today() + timedelta(days=40)).isoformat()
    response = client.post(
        "/leaves/request",
        data={"leave_type_id": "1", "start_date": too_far, "end_date": too_far, "reason": "Planned trip"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"only be requested up to 30 days" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 0

    valid = (date.today() + timedelta(days=7)).isoformat()
    response = client.post(
        "/leaves/request",
        data={"leave_type_id": "1", "start_date": valid, "end_date": valid, "reason": "Personal appointment"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 1


def test_pending_request_edit_obeys_policy_notice_window(tmp_path):
    app = setup_policy_app(tmp_path)
    with app.app_context():
        db = get_db()
        start = (date.today() + timedelta(days=10)).isoformat()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(1,1,?,?,1,'Existing request','pending')",
            (start, start),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    too_soon = (date.today() + timedelta(days=2)).isoformat()
    response = client.post(
        "/leaves/1/edit",
        data={"leave_type_id": "1", "start_date": too_soon, "end_date": too_soon, "reason": "Changed plans"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"violates the policy notice window" in response.data
    with app.app_context():
        row = get_db().execute("SELECT start_date FROM leave_requests WHERE id=1").fetchone()
        assert row["start_date"] == (date.today() + timedelta(days=10)).isoformat()


def test_admin_can_configure_notice_window_for_new_leave_type(tmp_path):
    app = setup_policy_app(tmp_path)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=2, role="admin")
    response = client.post(
        "/leave-types",
        data={
            "name": "Medical",
            "annual_days": "10",
            "min_days": "1",
            "max_days": "10",
            "minimum_notice_days": "2",
            "maximum_advance_days": "90",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        row = get_db().execute(
            "SELECT minimum_notice_days,maximum_advance_days FROM leave_type_request_rules WHERE leave_type_id=2"
        ).fetchone()
        assert row["minimum_notice_days"] == 2
        assert row["maximum_advance_days"] == 90
