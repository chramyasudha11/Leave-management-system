from app import create_app
from app.db import get_db, init_db
from werkzeug.security import generate_password_hash


def test_manager_dashboard_shows_request_totals(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "manager.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,'manager')", ("Manager", "manager@example.com", generate_password_hash("password123")))
        get_db().commit()
    client = app.test_client()
    client.post("/login", data={"email": "manager@example.com", "password": "password123"})
    response = client.get("/manager/dashboard")
    assert response.status_code == 200
    assert b"Manager dashboard" in response.data


def test_employee_cannot_open_manager_dashboard(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "employee.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Employee", "employee@example.com", generate_password_hash("password123")))
        get_db().commit()
    client = app.test_client()
    client.post("/login", data={"email": "employee@example.com", "password": "password123"})
    response = client.get("/manager/dashboard", follow_redirects=True)
    assert b"do not have permission" in response.data
