from app import create_app
from app.db import get_db, init_db


def test_employee_directory_csv_escapes_formula_like_names_and_emails(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "employee-csv-safety.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)",
            ("=HYPERLINK('https://bad.example')", "+SUM(1,1)", "hash"),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/admin/employees.csv")
    assert response.status_code == 200
    assert b"'=HYPERLINK" in response.data
    assert b"'+SUM" in response.data
