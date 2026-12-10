from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


def reversed_range_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "approval-range.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,?)",
            ("Administrator", "admin@example.com", generate_password_hash("password123"), "admin"),
        )
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual', 20)")
        cursor = db.execute(
            "INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)",
            ("February Employee", "february@example.com", generate_password_hash("password123")),
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(?,1,'2026-02-10','2026-02-10',1,'Personal')",
            (cursor.lastrowid,),
        )
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email": "admin@example.com", "password": "password123"})
    return client


def test_reversed_approval_date_range_is_normalized_before_query(tmp_path):
    client = reversed_range_client(tmp_path)
    response = client.get("/approvals?from_date=2026-02-28&to_date=2026-02-01")
    assert response.status_code == 200
    assert b"February Employee" in response.data
    assert b"dates have been reordered" in response.data
