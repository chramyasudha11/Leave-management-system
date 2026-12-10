from app import create_app
from app.db import get_db, init_db


def test_employee_dashboard_requires_login(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "dashboard.db")})
    with app.app_context():
        init_db()
    response = app.test_client().get("/dashboard")
    assert response.status_code == 302
    assert "/login" in response.location


def test_employee_dashboard_shows_empty_state(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "dashboard.db")})
    with app.app_context():
        init_db()
        db = get_db()
        from werkzeug.security import generate_password_hash
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Employee", "e@example.com", generate_password_hash("password123")))
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email": "e@example.com", "password": "password123"})
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"Welcome, Employee" in response.data
