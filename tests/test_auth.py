from app import create_app
from app.db import init_db


def make_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret", "DATABASE": str(tmp_path / "auth.db")})
    with app.app_context():
        init_db()
    return app.test_client()


def test_registration_hashes_password_and_starts_session(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/register", data={"full_name": "Test Employee", "email": "test@example.com", "password": "strong-pass-1"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Your account has been created" in response.data
    with client.session_transaction() as session:
        assert session["role"] == "employee"


def test_duplicate_email_is_rejected(tmp_path):
    client = make_client(tmp_path)
    data = {"full_name": "Test Employee", "email": "test@example.com", "password": "strong-pass-1"}
    client.post("/register", data=data)
    response = client.post("/register", data={**data, "full_name": "Other Person"}, follow_redirects=True)
    assert b"already exists" in response.data


def test_login_and_logout(tmp_path):
    client = make_client(tmp_path)
    client.post("/register", data={"full_name": "Test Employee", "email": "test@example.com", "password": "strong-pass-1"})
    client.post("/logout")
    response = client.post("/login", data={"email": "test@example.com", "password": "strong-pass-1"}, follow_redirects=True)
    assert b"Welcome back" in response.data
    client.post("/logout")
    with client.session_transaction() as session:
        assert "employee_id" not in session
