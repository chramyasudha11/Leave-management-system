from app import create_app
from app.db import get_db, init_db


def test_approval_queue_shows_approved_and_pending_team_overlap(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "coverage.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','hash','manager')")
        for name, email in [
            ("Requester", "requester@example.com"),
            ("Approved colleague", "approved@example.com"),
            ("Pending colleague", "pending@example.com"),
        ]:
            db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)", (name, email, "hash"))
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Engineering',1)")
        db.executemany("INSERT INTO team_members(team_id,employee_id) VALUES(1,?)", [(2,), (3,), (4,)])
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(2,1,'2099-06-10','2099-06-12',3,'Requester leave','pending')"
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(3,1,'2099-06-11','2099-06-13',3,'Approved overlap','approved')"
        )
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(4,1,'2099-06-09','2099-06-10',2,'Pending overlap','pending')"
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = client.get("/approvals")
    assert response.status_code == 200
    assert b"Team coverage" in response.data
    assert b"1 other team member(s) already have approved leave" in response.data
    assert b"1 have overlapping requests awaiting review" in response.data
    assert b"Coverage attention required" in response.data
