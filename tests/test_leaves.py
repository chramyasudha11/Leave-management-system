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
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(1,1,1)")
        db.commit()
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



def test_employee_leave_history_filters_by_status_and_year(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"leave-filters.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2026-01-05','2026-01-05',1,'Approved trip','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2025-02-05','2025-02-05',1,'Pending trip','pending')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.get("/leaves?status=approved&year=2026")
    assert response.status_code==200
    assert b"Approved trip" in response.data
    assert b"Pending trip" not in response.data


def test_employee_leave_history_is_paginated(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"leave-pages.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        for day in range(1,14):
            db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,?,?,1,?,'approved')",(f"2099-01-{day:02d}",f"2099-01-{day:02d}",f"Trip {day}"))
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    first=client.get("/leaves")
    second=client.get("/leaves?page=2")
    assert b"Showing 10 of 13 requests" in first.data
    assert b"Page 2 of 2" in second.data
    assert b"Trip 3" in second.data and b"Trip 13" not in second.data



def test_leave_balance_display_reserves_pending_requests(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"pending-balance.db")})
    year=date.today().year
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,?,?,2,'Approved trip','approved')",(f"{year}-01-05",f"{year}-01-06"))
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,?,?,3,'Pending trip','pending')",(f"{year}-02-05",f"{year}-02-07"))
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.get("/leaves")
    assert response.status_code==200
    assert b"2 approved" in response.data
    assert b"3 pending" in response.data
    assert b"15 days available" in response.data
