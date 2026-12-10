from datetime import date, timedelta
from app import create_app
from app.db import init_db, get_db


def setup_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "leaves.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual', 20)")
        db.commit()
    client = app.test_client()
    client.post("/register", data={"full_name": "Employee One", "email": "one@example.com", "password": "password123"})
    return app, client


def test_employee_can_submit_leave_request(tmp_path):
    app, client = setup_client(tmp_path)
    start = date.today() + timedelta(days=7)
    end = start + timedelta(days=1)
    response = client.post("/leaves/request", data={"leave_type_id": "1", "start_date": start.isoformat(), "end_date": end.isoformat(), "reason": "Personal work"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"submitted for approval" in response.data
    assert b"Pending" in response.data


def test_overlapping_request_is_blocked(tmp_path):
    app, client = setup_client(tmp_path)
    start = date.today() + timedelta(days=7)
    data = {"leave_type_id": "1", "start_date": start.isoformat(), "end_date": start.isoformat(), "reason": "Personal work"}
    client.post("/leaves/request", data=data)
    response = client.post("/leaves/request", data={**data, "reason": "Another reason"}, follow_redirects=True)
    assert b"overlaps an existing" in response.data
