from datetime import date

from app import create_app
from app.db import get_db, init_db


def test_admin_balance_overview_reconciles_adjustments_and_leave_usage(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "balance-overview.db"),
    })
    year = date.today().year
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Sick',5)")
        db.execute(
            "INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) "
            "VALUES(2,1,?,2,'Carry-over',1)",
            (year,),
        )
        start = str(year) + "-01-10"
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,?,?,4,'Annual trip','approved')",
            (start, start),
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,?,?,3,'Pending trip','pending')",
            (start, start),
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,2,?,?,7,'Sick leave','approved')",
            (start, start),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/admin/balance-overview/?year=" + str(year) + "&employee=Worker")
    assert response.status_code == 200
    assert b"Worker" in response.data
    assert b"Annual" in response.data
    assert b"Sick" in response.data
    assert b"15" in response.data
    assert b"2" in response.data

    export = client.get("/admin/balance-overview/export.csv?year=" + str(year) + "&employee=Worker")
    assert export.status_code == 200
    assert b"Entitlement,Approved days,Pending days,Available days,Overdrawn days" in export.data
    assert b"Carry-over" not in export.data


def test_balance_overview_is_admin_only(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "balance-access.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    assert client.get("/admin/balance-overview/").status_code == 302
    assert client.get("/admin/balance-overview/export.csv").status_code == 302
