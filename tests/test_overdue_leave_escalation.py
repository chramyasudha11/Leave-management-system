from app import create_app
from app.db import get_db, init_db


def setup_escalation_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "escalation.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Other Manager','other@example.com','hash','manager')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team A',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,3)")
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status,created_at) "
            "VALUES(3,1,'2099-04-10','2099-04-11',2,'Family travel','pending',datetime('now','-5 days'))"
        )
        db.commit()
    return app


def test_manager_escalates_overdue_request_and_admin_resolves_it(tmp_path):
    app = setup_escalation_app(tmp_path)
    manager = app.test_client()
    with manager.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    response = manager.post("/approvals/1/escalate", follow_redirects=True)
    assert response.status_code == 200
    assert b"escalated to administrators" in response.data
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM leave_escalations WHERE leave_request_id=1").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM notifications WHERE employee_id=2 AND title='Overdue leave approval escalated'").fetchone()[0] == 1

    admin = app.test_client()
    with admin.session_transaction() as session:
        session.update(employee_id=2, role="admin")
    queue = admin.get("/admin/leave-escalations")
    assert queue.status_code == 200
    assert b"Worker" in queue.data
    resolved = admin.post(
        "/admin/leave-escalations/1/resolve",
        data={"admin_comment": "Reviewing this request today."},
        follow_redirects=True,
    )
    assert resolved.status_code == 200
    with app.app_context():
        row = get_db().execute("SELECT status,admin_comment,resolved_by FROM leave_escalations WHERE id=1").fetchone()
        assert row["status"] == "resolved"
        assert row["admin_comment"] == "Reviewing this request today."
        assert row["resolved_by"] == 2


def test_escalation_rejects_recent_or_unassigned_requests(tmp_path):
    app = setup_escalation_app(tmp_path)
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(3,1,'2099-05-10','2099-05-11',2,'Recent request','pending')"
        )
        db.commit()
    manager = app.test_client()
    with manager.session_transaction() as session:
        session.update(employee_id=4, role="manager")
    denied = manager.post("/approvals/1/escalate")
    assert denied.status_code == 403
    with manager.session_transaction() as session:
        session.update(employee_id=1, role="manager")
    recent = manager.post("/approvals/2/escalate", follow_redirects=True)
    assert recent.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_escalations").fetchone()[0] == 0
