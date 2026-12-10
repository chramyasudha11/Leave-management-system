from app import create_app
from app.db import get_db, init_db
from werkzeug.security import generate_password_hash


def admin_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "admin.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,'admin')", ("Admin User", "admin@example.com", generate_password_hash("password123")))
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Employee User", "employee@example.com", generate_password_hash("password123")))
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email": "admin@example.com", "password": "password123"})
    return app, client


def test_admin_can_change_employee_role(tmp_path):
    app, client = admin_client(tmp_path)
    response = client.post("/admin/employees/2", data={"role": "manager", "is_active": "1"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT role FROM employees WHERE id=2").fetchone()["role"] == "manager"


def test_admin_cannot_demote_self(tmp_path):
    app, client = admin_client(tmp_path)
    response = client.post("/admin/employees/1", data={"role": "employee", "is_active": "1"}, follow_redirects=True)
    assert b"cannot deactivate or demote" in response.data
