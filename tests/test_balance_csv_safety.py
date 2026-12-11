from app import create_app
from app.db import get_db, init_db


def test_balance_adjustment_csv_escapes_formula_like_reasons(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "balance-csv-safety.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(2,1,2026,2,?,1)",
            ("=HYPERLINK('https://bad.example')",),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/admin/leave-balances/export.csv")
    assert response.status_code == 200
    assert b"'=HYPERLINK" in response.data
