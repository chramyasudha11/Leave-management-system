from app import create_app
from app.db import get_db, init_db


def test_notification_csv_escapes_spreadsheet_formula_cells(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "notification-csv-safety.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute(
            "INSERT INTO notifications(employee_id,title,message,target_url) VALUES(1,?,?,?)",
            ("=HYPERLINK('https://bad.example')", "+SUM(1,1)", "@dangerous"),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    response = client.get("/notifications/export.csv")
    assert response.status_code == 200
    assert b"'=HYPERLINK" in response.data
    assert b"'+SUM" in response.data
    assert b"'@dangerous" in response.data
