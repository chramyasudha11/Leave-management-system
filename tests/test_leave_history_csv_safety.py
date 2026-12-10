from app import create_app
from app.db import get_db, init_db


def test_personal_leave_history_csv_escapes_formula_like_user_text(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "leave-history-csv-safety.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2099-01-05','2099-01-05',1,?,'pending')",
            ("=HYPERLINK('https://bad.example')",),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    response = client.get("/leaves/my-history.csv")
    assert response.status_code == 200
    assert b"'=HYPERLINK" in response.data
