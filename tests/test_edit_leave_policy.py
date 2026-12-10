from app import create_app
from app.db import get_db, init_db


def test_admin_can_update_leave_policy_limits(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"policy-edit.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.post("/leave-types/1/edit",data={"name":"Annual Leave","annual_days":"24","min_days":"2","max_days":"10","description":"Updated allowance"},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        row=get_db().execute("SELECT name,annual_days FROM leave_types WHERE id=1").fetchone()
        limits=get_db().execute("SELECT min_days,max_days FROM leave_type_limits WHERE leave_type_id=1").fetchone()
        assert row["name"]=="Annual Leave" and row["annual_days"]==24
        assert limits["min_days"]==2 and limits["max_days"]==10
