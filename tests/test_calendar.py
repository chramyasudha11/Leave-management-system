from app import create_app
from app.db import get_db, init_db


def calendar_client(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"calendar.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role="employee")
    return app,client


def test_employee_calendar_shows_own_pending_leave(tmp_path):
    app,client=calendar_client(tmp_path)
    with app.app_context():
        get_db().execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        get_db().execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(1,1,'2099-04-10','2099-04-11',2,'Family event')")
        get_db().commit()
    response=client.get("/calendar/?year=2099&month=4")
    assert response.status_code==200 and b"Family event" in response.data


def test_employee_calendar_displays_company_holidays_for_selected_month(tmp_path):
    app,client=calendar_client(tmp_path)
    with app.app_context():
        get_db().execute("INSERT INTO holidays(holiday_date,name) VALUES('2099-04-14','Spring Holiday')")
        get_db().execute("INSERT INTO holidays(holiday_date,name) VALUES('2099-05-01','May Day')")
        get_db().commit()
    response=client.get("/calendar/?year=2099&month=4")
    assert response.status_code==200
    assert b"Spring Holiday" in response.data
    assert b"May Day" not in response.data


def test_personal_calendar_can_filter_pending_and_approved_leave(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"calendar-status.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2099-04-10','2099-04-10',1,'Pending trip','pending')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2099-04-15','2099-04-15',1,'Approved trip','approved')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role="employee")
    pending=client.get("/calendar/?year=2099&month=4&status=pending")
    assert b"Pending trip" in pending.data and b"Approved trip" not in pending.data
    approved=client.get("/calendar/?year=2099&month=4&status=approved")
    assert b"Approved trip" in approved.data and b"Pending trip" not in approved.data
