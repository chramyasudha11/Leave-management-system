from app import create_app
from app.db import get_db, init_db


def test_admin_carry_forward_transfers_capped_unused_balance_once(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "carry-forward.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) "
            "VALUES(2,1,2025,2,'Previous correction',1)"
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,'2025-03-10','2025-03-10',4,'Used','approved')"
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,'2025-05-10','2025-05-10',3,'Reserved','pending')"
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    preview = client.get("/admin/leave-balances/carry-forward/?source_year=2025&cap=5")
    assert preview.status_code == 200
    assert b"Total days to transfer" in preview.data
    assert b"Worker" in preview.data
    response = client.post(
        "/admin/leave-balances/carry-forward/",
        data={"source_year": "2025", "cap": "5"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        db = get_db()
        adjustment = db.execute(
            "SELECT adjustment_days,reason FROM leave_balance_adjustments "
            "WHERE employee_id=2 AND leave_type_id=1 AND balance_year=2026"
        ).fetchone()
        assert adjustment["adjustment_days"] == 5
        assert adjustment["reason"] == "Carry-forward from 2025"
        assert db.execute("SELECT COUNT(*) FROM leave_carry_forward_runs WHERE source_year=2025").fetchone()[0] == 1
    second = client.post(
        "/admin/leave-balances/carry-forward/",
        data={"source_year": "2025", "cap": "5"},
        follow_redirects=True,
    )
    assert second.status_code == 200
    with app.app_context():
        db = get_db()
        assert db.execute(
            "SELECT COUNT(*) FROM leave_balance_adjustments WHERE employee_id=2 AND balance_year=2026"
        ).fetchone()[0] == 1


def test_carry_forward_preview_and_execution_are_admin_only(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "carry-forward-access.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    assert client.get("/admin/leave-balances/carry-forward/").status_code == 302
    assert client.post(
        "/admin/leave-balances/carry-forward/",
        data={"source_year": "2025", "cap": "5"},
    ).status_code == 302
