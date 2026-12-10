from app import create_app
from app.db import get_db, init_db


def test_manager_team_calendar_excludes_other_teams(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"team-calendar.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Team member','t@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other member','o@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-03-02','2099-03-02',1,'Team','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(3,1,'2099-03-03','2099-03-03',1,'Outside','approved')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="manager")
    response=client.get("/team-calendar/?year=2099&month=3")
    assert response.status_code==200 and b"Team member" in response.data and b"Other member" not in response.data



def test_manager_can_export_only_assigned_team_calendar(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"team-calendar-export.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Team member','t@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other member','o@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-03-02','2099-03-02',1,'Team','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(3,1,'2099-03-03','2099-03-03',1,'Outside','approved')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="manager")
    response=client.get("/team-calendar/export.csv?year=2099&month=3")
    assert response.status_code==200
    assert b"Team member" in response.data
    assert b"Other member" not in response.data
    assert b"text/csv" in response.headers["Content-Type"]
