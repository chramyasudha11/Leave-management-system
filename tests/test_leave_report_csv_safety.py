from app import create_app
from app.db import get_db, init_db


def test_leave_report_csv_escapes_formula_like_request_text(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "leave-report-csv-safety.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,manager_comment) VALUES(2,1,'2099-01-05','2099-01-05',1,?,?)",
            ("=HYPERLINK('https://bad.example')", "+SUM(1,1)"),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/reports/leave-requests.csv")
    assert response.status_code == 200
    assert b"'=HYPERLINK" in response.data
    assert b"'+SUM" in response.data
