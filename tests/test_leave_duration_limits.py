from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def test_leave_type_maximum_duration_is_enforced(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "duration.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_type_limits(leave_type_id,min_days,max_days) VALUES(1,1,2)")
        db.execute("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(1,1,1)")
        db.commit()
    start = date.today() + timedelta(days=14)
    while start.weekday() != 0:
        start += timedelta(days=1)
    end = start + timedelta(days=2)
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    response = client.post(
        "/leaves/request",
        data={"leave_type_id": "1", "start_date": start.isoformat(), "end_date": end.isoformat(), "reason": "Trip"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"between 1 and 2" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 0
