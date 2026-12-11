from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


def sorted_queue_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "approval-sort.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,?)",
            ("Administrator", "admin@example.com", generate_password_hash("password123"), "admin"),
        )
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual', 20)")
        for name, email, start in (
            ("Later Leave", "later@example.com", "2027-05-20"),
            ("Earlier Leave", "earlier@example.com", "2027-01-10"),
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


def test_approval_queue_can_sort_by_earliest_leave_date(tmp_path):
    client = sorted_queue_client(tmp_path)
    response = client.get("/approvals?sort=soonest")
    assert response.status_code == 200
    assert response.data.index(b"Earlier Leave") < response.data.index(b"Later Leave")


def test_approval_queue_uses_safe_default_for_unknown_sort(tmp_path):
    client = sorted_queue_client(tmp_path)
    response = client.get("/approvals?sort=not-a-valid-column")
    assert response.status_code == 200
    assert b"Oldest submitted" in response.data
