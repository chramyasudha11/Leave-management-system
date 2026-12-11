from app import create_app
from app.db import get_db, init_db


def test_admin_can_create_team_and_assign_employee(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"teams.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    assert client.post("/admin/teams/",data={"name":"Support","manager_id":"1"}).status_code==302
    assert client.post("/admin/teams/1/members",data={"employee_ids":"2"}).status_code==302
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM team_members WHERE team_id=1 AND employee_id=2").fetchone()[0]==1
