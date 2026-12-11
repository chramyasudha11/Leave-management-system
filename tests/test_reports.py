from app import create_app
from app.db import get_db, init_db


def report_client(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "reports.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Operations',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-01-05','2099-01-05',1,'Trip','approved')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "manager"
    return client


def test_manager_can_download_csv_report(tmp_path):
    client = report_client(tmp_path)
    response = client.get("/reports/leave-requests.csv?status=approved")
    assert response.status_code == 200
    assert "text/csv" in response.headers["Content-Type"]
    assert b"Employee" in response.data
    assert b"Trip" in response.data


def test_employee_cannot_download_reports(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "reports-role.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','hash')")
        get_db().commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "employee"
    response = client.get("/reports/leave-requests.csv", follow_redirects=True)
    assert b"do not have permission" in response.data
