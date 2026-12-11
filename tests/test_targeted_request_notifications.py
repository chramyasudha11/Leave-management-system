from datetime import date, timedelta
from app import create_app
from app.db import get_db, init_db


def test_new_request_notifies_assigned_manager_and_admin_only(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"reviewer-notifications.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Other Manager','o@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Worker Team',2)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,4)")
        db.execute("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(4,1,1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=4,full_name="Worker",role="employee")
    start = date.today() + timedelta(days=14)
    while start.weekday() >= 5:
        start += timedelta(days=1)
    client.post("/leaves/request",data={"leave_type_id":"1","start_date":start.isoformat(),"end_date":start.isoformat(),"reason":"Personal"})
    with app.app_context():
        recipients={row[0] for row in get_db().execute("SELECT employee_id FROM notifications").fetchall()}
        assert recipients=={1,2}
