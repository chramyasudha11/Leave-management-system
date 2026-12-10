import sqlite3
from app import create_app
from app.db import init_db, get_db


def test_database_initialization_creates_core_tables(tmp_path):
    database = str(tmp_path / "test.db")
    app = create_app({"TESTING": True, "DATABASE": database})
    with app.app_context():
        init_db()
        names = {row[0] for row in get_db().execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"employees", "leave_types", "leave_requests"}.issubset(names)


def test_employee_email_is_unique(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("A User", "a@example.com", "hash"))
        try:
            db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", ("Another User", "A@example.com", "hash"))
            assert False, "Duplicate email should be rejected"
        except sqlite3.IntegrityError:
            pass
