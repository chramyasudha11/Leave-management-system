from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "comments.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','x','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Other','other@example.com','x','manager')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team A',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        start = (date.today() + timedelta(days=15)).isoformat()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(2,1,?,?,2,'Family event')",
            (start, start),
        )
        db.commit()
    return app


def login(client, employee_id, role):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role=role)


def test_employee_can_add_comment_to_own_request(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2, "employee")
    response = client.post("/leaves/1/comments", data={"body": "I can provide a handover plan."}, follow_redirects=True)
    assert response.status_code == 200
    assert b"I can provide a handover plan." in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_request_comments WHERE leave_request_id=1").fetchone()[0] == 1


def test_assigned_manager_can_view_and_comment_but_unassigned_manager_cannot(tmp_path):
    app = setup_app(tmp_path)
    manager = app.test_client()
    login(manager, 1, "manager")
    response = manager.get("/leaves/1/history")
    assert response.status_code == 200
    posted = manager.post("/leaves/1/comments", data={"body": "Please confirm coverage."})
    assert posted.status_code == 302

    other = app.test_client()
    login(other, 3, "manager")
    assert other.get("/leaves/1/history").status_code == 403
    assert other.post("/leaves/1/comments", data={"body": "Unauthorized"}).status_code == 403


def test_comment_length_is_validated(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2, "employee")
    response = client.post("/leaves/1/comments", data={"body": " "}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_request_comments").fetchone()[0] == 0
