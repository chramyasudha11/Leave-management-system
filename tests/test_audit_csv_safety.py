from app import create_app
from app.db import get_db, init_db


def test_audit_csv_escapes_formula_like_event_details(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "audit-csv-safety.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute(
            "INSERT INTO audit_logs(actor_id,action,entity_type,entity_id,details) VALUES(1,?,?,?,?)",
            ("=IMPORTXML('https://bad.example')", "employee", 1, "+SUM(1,1)"),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/admin/audit.csv")
    assert response.status_code == 200
    assert b"'=IMPORTXML" in response.data
    assert b"'+SUM" in response.data
