from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def test_manager_dashboard_limits_metrics_and_upcoming_leave_to_own_team(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "manager-scope.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Team Member','member@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other Employee','other@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Support',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        start = (date.today() + timedelta(days=5)).isoformat()
        end = (date.today() + timedelta(days=6)).isoformat()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,?,?,2,'Team absence','approved')",
            (start, end),
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(3,1,?,?,2,'Private outside request','pending')",
            (start, end),
        )
        db.commit()

    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = client.get("/manager/dashboard")
    assert response.status_code == 200
    assert b"Team absence" not in response.data
    assert b"Team Member" in response.data
    assert b"Other Employee" not in response.data
    assert b"Private outside request" not in response.data
    assert b"Upcoming team absences" in response.data


def test_admin_dashboard_can_view_company_wide_workload(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "admin-scope.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-01-05','2099-01-05',1,'Company request','pending')"
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.get("/manager/dashboard")
    assert response.status_code == 200
    assert b"Company request" in response.data
