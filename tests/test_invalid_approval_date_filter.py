from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


def test_invalid_approval_date_filter_is_cleared_safely(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "invalid-approval-date.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?,?)",
            ("Administrator", "admin@example.com", generate_password_hash("password123"), "admin"),
        )
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        employee = db.execute(
            "INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)",
            ("Test Employee", "employee@example.com", generate_password_hash("password123")),
        ).lastrowid
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(?,1,'2026-02-10','2026-02-10',1,'Personal')",
            (employee,),
        )
        db.commit()
    client = app.test_client()
    client.post("/login", data={"email": "admin@example.com", "password": "password123"})
    response = client.get("/approvals?from_date=not-a-date&to_date=2026-02-28")
    assert response.status_code == 200
    assert b"Test Employee" in response.data
    assert b"invalid range was cleared" in response.data
