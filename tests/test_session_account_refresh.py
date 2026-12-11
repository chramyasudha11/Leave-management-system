from app import create_app
from app.db import get_db, init_db


def test_deactivated_employee_session_is_invalidated(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"session-status.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        get_db().commit()
    client=app.test_client()
    with client.session_transaction() as s:
        s.update(employee_id=1,full_name="Worker",role="employee")
    with app.app_context():
        get_db().execute("UPDATE employees SET is_active=0 WHERE id=1")
        get_db().commit()
    response=client.get("/leaves")
    assert response.status_code==302
    with client.session_transaction() as s:
        assert "employee_id" not in s


def test_changed_role_is_reflected_in_existing_session(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"session-role.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        get_db().commit()
    client=app.test_client()
    with client.session_transaction() as s:
        s.update(employee_id=1,full_name="Worker",role="employee")
    with app.app_context():
        get_db().execute("UPDATE employees SET role='manager' WHERE id=1")
        get_db().commit()
    client.get("/health")
    with client.session_transaction() as s:
        assert s["role"]=="manager"
