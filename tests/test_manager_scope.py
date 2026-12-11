from app import create_app
from app.db import get_db, init_db


def test_manager_only_sees_requests_from_assigned_team(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"scope.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Member','member@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other','other@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team A',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(2,1,'2099-01-05','2099-01-05',1,'Team request')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(3,1,'2099-01-06','2099-01-06',1,'Outside request')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="manager")
    response=client.get("/approvals")
    assert response.status_code==200
    assert b"Team request" in response.data and b"Outside request" not in response.data
