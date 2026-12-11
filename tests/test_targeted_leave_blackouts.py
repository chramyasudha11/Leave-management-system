from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db


def setup_targeted_blackout_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "targeted-blackout.db"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Team Worker','team@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Outside Worker','outside@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Sick',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Operations',3)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,1)")
        db.executemany("INSERT INTO leave_policy_acknowledgements(employee_id,leave_type_id,policy_version) VALUES(?,?,1)", [(1,1),(1,2),(2,1),(2,2)])
        start = (date.today() + timedelta(days=14)).isoformat()
        end = (date.today() + timedelta(days=16)).isoformat()
        db.execute(
            "INSERT INTO leave_blackout_rules(name,start_date,end_date,leave_type_id,team_id,created_by) "
            "VALUES('Annual stocktake',?,?,1,1,3)",
            (start, end),
        )
        db.commit()
    return app, start, end


def test_targeted_blackout_applies_only_to_matching_team_and_leave_type(tmp_path):
    app, start, end = setup_targeted_blackout_app(tmp_path)
    team_worker = app.test_client()
    with team_worker.session_transaction() as session:
        session.update(employee_id=1, role="employee", full_name="Team Worker")
    blocked = team_worker.post(
        "/leaves/request",
        data={"leave_type_id": "1", "start_date": start, "end_date": end, "reason": "Personal plans"},
        follow_redirects=True,
    )
    assert blocked.status_code == 200
    assert b"Annual stocktake" in blocked.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 0

    different_type = team_worker.post(
        "/leaves/request",
        data={"leave_type_id": "2", "start_date": start, "end_date": end, "reason": "Medical appointment"},
        follow_redirects=True,
    )
    assert different_type.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 1

    outside_worker = app.test_client()
    with outside_worker.session_transaction() as session:
        session.update(employee_id=2, role="employee", full_name="Outside Worker")
    outside_team = outside_worker.post(
        "/leaves/request",
        data={"leave_type_id": "1", "start_date": start, "end_date": end, "reason": "Personal plans"},
        follow_redirects=True,
    )
    assert outside_team.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 2


def test_targeted_blackout_is_enforced_when_editing_pending_request(tmp_path):
    app, start, end = setup_targeted_blackout_app(tmp_path)
    with app.app_context():
        db = get_db()
        existing_start = (date.today() + timedelta(days=7)).isoformat()
        existing_end = (date.today() + timedelta(days=8)).isoformat()
        db.execute(
            "INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) "
            "VALUES(1,1,?,?,2,'Existing request','pending')",
            (existing_start, existing_end),
        )
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    response = client.post(
        "/leaves/1/edit",
        data={"leave_type_id": "1", "start_date": start, "end_date": end, "reason": "Updated plans"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"blackout" in response.data.lower()
    with app.app_context():
        row = get_db().execute("SELECT start_date FROM leave_requests WHERE id=1").fetchone()
        assert row["start_date"] == existing_start


def test_admin_can_create_and_delete_targeted_blackout_rule(tmp_path):
    app, start, end = setup_targeted_blackout_app(tmp_path)
    admin = app.test_client()
    with admin.session_transaction() as session:
        session.update(employee_id=3, role="admin")
    page = admin.get("/admin/blackout-rules/")
    assert page.status_code == 200
    response = admin.post(
        "/admin/blackout-rules/",
        data={"name": "Quarter close", "start_date": start, "end_date": end, "leave_type_id": "", "team_id": ""},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        row = get_db().execute("SELECT id FROM leave_blackout_rules WHERE name='Quarter close'").fetchone()
        assert row is not None
    deleted = admin.post("/admin/blackout-rules/" + str(row["id"]) + "/delete", follow_redirects=True)
    assert deleted.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_blackout_rules WHERE name='Quarter close'").fetchone()[0] == 0
