from app import create_app
from app.db import get_db, init_db


def test_leave_request_is_blocked_during_blackout_period(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"blackout.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_blackout_periods(name,start_date,end_date) VALUES('Year end close','2099-12-20','2099-12-31')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.post("/leaves/request",data={"leave_type_id":"1","start_date":"2099-12-21","end_date":"2099-12-22","reason":"Trip"},follow_redirects=True)
    assert response.status_code==200 and b"blackout" in response.data.lower()
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0]==0
