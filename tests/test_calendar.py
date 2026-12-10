from app import create_app
from app.db import get_db, init_db


def test_employee_calendar_shows_own_pending_leave(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"calendar.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(1,1,'2099-04-10','2099-04-11',2,'Family event')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.get("/calendar/?year=2099&month=4")
    assert response.status_code==200 and b"Family event" in response.data
