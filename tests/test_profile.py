from app import create_app
from app.db import get_db, init_db
from werkzeug.security import check_password_hash, generate_password_hash


def profile_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "profile.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Profile User", "profile@example.com", generate_password_hash("Oldpassword1")))
        get_db().commit()
    client = app.test_client()
    client.post("/login", data={"email": "profile@example.com", "password": "Oldpassword1"})
    return app, client


def test_employee_can_update_profile_name_and_email(tmp_path):
    app, client = profile_client(tmp_path)
    response = client.post("/profile/", data={"full_name": "Updated User", "email": "updated@example.com"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        row = get_db().execute("SELECT full_name,email FROM employees").fetchone()
        assert row["full_name"] == "Updated User"
        assert row["email"] == "updated@example.com"


def test_employee_can_change_password_with_current_password(tmp_path):
    app, client = profile_client(tmp_path)
    client.post("/profile/password", data={"current_password": "Oldpassword1", "new_password": "Newpassword123", "confirm_password": "Newpassword123"})
    with app.app_context():
        hashed = get_db().execute("SELECT password_hash FROM employees").fetchone()[0]
        assert check_password_hash(hashed, "Newpassword123")



def test_password_change_rejects_mismatched_confirmation(tmp_path):
    app, client = profile_client(tmp_path)
    client.post("/profile/password", data={"current_password": "Oldpassword1", "new_password": "Newpassword123", "confirm_password": "Different123"})
    with app.app_context():
        hashed = get_db().execute("SELECT password_hash FROM employees").fetchone()[0]
        assert check_password_hash(hashed, "Oldpassword1")


def test_password_change_rejects_weak_password(tmp_path):
    app, client = profile_client(tmp_path)
    client.post("/profile/password", data={"current_password": "Oldpassword1", "new_password": "weakpassword", "confirm_password": "weakpassword"})
    with app.app_context():
        hashed = get_db().execute("SELECT password_hash FROM employees").fetchone()[0]
        assert check_password_hash(hashed, "Oldpassword1")


def test_password_change_rejects_reusing_current_password(tmp_path):
    app, client = profile_client(tmp_path)
    client.post("/profile/password", data={"current_password": "Oldpassword1", "new_password": "Oldpassword1", "confirm_password": "Oldpassword1"})
    with app.app_context():
        hashed = get_db().execute("SELECT password_hash FROM employees").fetchone()[0]
        assert check_password_hash(hashed, "Oldpassword1")
