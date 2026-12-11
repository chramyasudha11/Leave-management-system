from app import create_app
from app.db import get_db, init_db
from werkzeug.security import generate_password_hash


def test_profile_and_password_changes_are_audited_without_secrets(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "profile-audit.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)",
            ("Profile User", "profile@example.com", generate_password_hash("Oldpassword1")),
        )
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email": "profile@example.com", "password": "Oldpassword1"})
    client.post("/profile/", data={"full_name": "Updated User", "email": "updated@example.com"})
    client.post("/profile/password", data={
        "current_password": "Oldpassword1",
        "new_password": "Newpassword123",
        "confirm_password": "Newpassword123",
    })
    with app.app_context():
        events = get_db().execute("SELECT action,details FROM audit_logs ORDER BY id").fetchall()
        assert [row["action"] for row in events] == ["profile_updated", "password_changed"]
        assert "Newpassword123" not in " ".join(row["details"] for row in events)
        assert "Oldpassword1" not in " ".join(row["details"] for row in events)
