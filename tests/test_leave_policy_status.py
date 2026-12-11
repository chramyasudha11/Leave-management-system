from app import create_app
from app.db import get_db, init_db


def test_admin_can_archive_and_restore_leave_type(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"policy.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    client.post("/leave-types/1/toggle")
    with app.app_context():
        assert get_db().execute("SELECT is_active FROM leave_types WHERE id=1").fetchone()[0]==0
    client.post("/leave-types/1/toggle")
    with app.app_context():
        assert get_db().execute("SELECT is_active FROM leave_types WHERE id=1").fetchone()[0]==1
