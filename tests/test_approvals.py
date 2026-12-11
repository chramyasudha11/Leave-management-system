from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from app import create_app
from app.db import init_db, get_db


def setup_manager_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "approval.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,?)", ("Team Manager", "manager@example.com", generate_password_hash("password123"), "manager"))
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Employee One", "employee@example.com", generate_password_hash("password123")))
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        start = (date.today() + timedelta(days=8)).isoformat()
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Operations',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(2,1,?,?,1,'Personal work')", (start,start))
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email":"manager@example.com", "password":"password123"})
    return client


def test_manager_can_approve_pending_request(tmp_path):
    client = setup_manager_client(tmp_path)
    response = client.post("/approvals/1", data={"decision":"approved", "manager_comment":"Approved"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Leave request approved" in response.data


def test_manager_cannot_review_same_request_twice(tmp_path):
    client = setup_manager_client(tmp_path)
    client.post("/approvals/1", data={"decision":"rejected", "manager_comment":"Insufficient coverage"})
    response = client.post("/approvals/1", data={"decision":"approved"}, follow_redirects=True)
    assert b"no longer pending" in response.data


def test_employee_cannot_access_approval_queue(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "employee.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Employee One", "employee@example.com", generate_password_hash("password123")))
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email":"employee@example.com", "password":"password123"})
    response = client.get("/approvals", follow_redirects=True)
    assert response.status_code == 200
    assert b"do not have permission" in response.data
