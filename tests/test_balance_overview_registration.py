from app import create_app
from app.db import get_db, init_db


def test_admin_balance_overview_blueprint_is_registered(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "balance-blueprint.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute(
            "INSERT INTO employees(full_name,email,password_hash,role) "
            "VALUES('Admin','admin@example.com','hash','admin')"
        )
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/admin/balance-overview/")
    assert response.status_code == 200
    assert b"Employee leave balance overview" in response.data
