from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


def approval_filter_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "approval-filters.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,?)",
            ("Administrator", "admin@example.com", generate_password_hash("password123"), "admin"),
        )
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual', 20)")
        for name, email, start in (
            ("Alice January", "alice@example.com", "2026-01-10"),
            ("Bob February", "bob@example.com", "2026-02-10"),
            ("Cara March", "cara@example.com", "2026-03-10"),
        ):
            cursor = db.execute(
                "INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)",
                (name, email, generate_password_hash("password123")),
            )
            db.execute(
                "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(?,1,?,?,1,'Personal')",
                (cursor.lastrowid, start, start),
            )
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email": "admin@example.com", "password": "password123"})
    return client


def test_approval_queue_filters_requests_by_start_date_range(tmp_path):
    client = approval_filter_client(tmp_path)
    response = client.get("/approvals?from_date=2026-02-01&to_date=2026-02-28")
    assert response.status_code == 200
    assert b"Bob February" in response.data
    assert b"Alice January" not in response.data
    assert b"Cara March" not in response.data


def test_approval_queue_preserves_date_filters_in_pagination_links(tmp_path):
    client = approval_filter_client(tmp_path)
    response = client.get("/approvals?from_date=2026-02-01&to_date=2026-02-28")
    assert b"from_date=2026-02-01" in response.data
    assert b"to_date=2026-02-28" in response.data
