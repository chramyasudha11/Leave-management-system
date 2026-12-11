from app import create_app
from app.db import get_db, init_db


def test_manager_analytics_export_is_filtered_to_team_and_leave_type(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"analytics-export.db")})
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
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,2,'2099-03-02','2099-03-02',2,'Sick leave','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(3,2,'2099-03-03','2099-03-03',5,'Other team','approved')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="manager")
    response=client.get("/analytics/export.csv?year=2099&leave_type_id=2")
    assert response.status_code==200
    assert b"2099,3,1,2,1,0" in response.data
    assert b"5" not in response.data
    assert response.headers["Content-Type"].startswith("text/csv")


def test_analytics_export_requires_manager_or_admin(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"analytics-export-denied.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    assert client.get("/analytics/export.csv").status_code==302
