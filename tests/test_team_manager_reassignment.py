from app import create_app
from app.db import get_db, init_db


def test_admin_can_reassign_team_manager(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"team-manager.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager One','m1@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager Two','m2@example.com','hash','manager')")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Support',2)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.post("/admin/teams/1/manager",data={"manager_id":"3"})
    assert response.status_code==302
    with app.app_context():
        assert get_db().execute("SELECT manager_id FROM teams WHERE id=1").fetchone()[0]==3


def test_inactive_employee_cannot_become_team_manager(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"team-manager-inactive.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role,is_active) VALUES('Disabled','d@example.com','hash','manager',0)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Support',1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    client.post("/admin/teams/1/manager",data={"manager_id":"2"})
    with app.app_context():
        assert get_db().execute("SELECT manager_id FROM teams WHERE id=1").fetchone()[0]==1
