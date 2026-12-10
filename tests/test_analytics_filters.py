from app import create_app
from app.db import get_db, init_db


def test_analytics_can_filter_by_leave_type_and_keep_manager_scope(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"analytics-type-filter.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other','o@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Sick',10)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-03-02','2099-03-02',1,'Annual leave','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,2,'2099-03-03','2099-03-03',2,'Sick leave','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(3,1,'2099-03-04','2099-03-04',4,'Other team','approved')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="manager")
    response=client.get("/analytics/?year=2099&leave_type_id=2")
    assert response.status_code==200
    assert b"Sick" in response.data
    assert b"2" in response.data
