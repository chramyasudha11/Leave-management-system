from datetime import date, timedelta
from app import create_app
from app.db import get_db, init_db


def cancellation_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "cancel.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','cancel@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        future = (date.today() + timedelta(days=5)).isoformat()
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(1,1,?,?,1,'Reason')", (future,future))
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "employee"
    return app, client


def test_employee_can_cancel_own_pending_request(tmp_path):
    app, client = cancellation_client(tmp_path)
    response = client.post("/leaves/1/cancel", follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()["status"] == "cancelled"


def test_employee_cannot_cancel_another_employee_request(tmp_path):
    app, client = cancellation_client(tmp_path)
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other','other@example.com','hash')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) SELECT 2,1,start_date,end_date,1,'Other' FROM leave_requests WHERE id=1")
        db.commit()
    response = client.post("/leaves/2/cancel", follow_redirects=True)
    assert b"not found" in response.data
