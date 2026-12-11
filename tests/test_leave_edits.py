from datetime import date, timedelta
from app import create_app
from app.db import get_db, init_db


def test_employee_can_edit_own_future_pending_request(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"edit.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        start = date.today() + timedelta(days=14)
        while start.weekday() >= 5:
            start += timedelta(days=1)
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(1,1,?,?,1,'Old reason')", (start.isoformat(), start.isoformat()))
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    updated = start + timedelta(days=1)
    while updated.weekday() >= 5:
        updated += timedelta(days=1)
    response=client.post("/leaves/1/edit",data={"leave_type_id":"1","start_date":updated.isoformat(),"end_date":updated.isoformat(),"reason":"Updated reason"},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        assert get_db().execute("SELECT reason FROM leave_requests WHERE id=1").fetchone()[0]=="Updated reason"
