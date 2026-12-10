from datetime import date, timedelta

from app import create_app
from app.db import get_db, init_db
from app.leaves import business_days
from app.workweek import get_working_weekdays


def test_default_company_workweek_is_monday_to_friday(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "week.db")})
    with app.app_context():
        init_db()
        assert get_working_weekdays() == {0, 1, 2, 3, 4}


def test_admin_can_configure_saturday_as_a_working_day(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "weekend.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','x','admin')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.post("/admin/workweek/", data={"weekdays": ["0", "5"]}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_working_weekdays() == {0, 5}


def test_business_day_count_uses_configured_weekdays_and_holidays(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "count.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO company_working_days(weekday) VALUES(0)")
        db.execute("INSERT INTO company_working_days(weekday) VALUES(5)")
        db.commit()
        saturday = date(2027, 1, 2)
        monday = date(2027, 1, 4)
        assert business_days(saturday, monday, set(), get_working_weekdays()) == 2
        assert business_days(saturday, monday, {saturday}, get_working_weekdays()) == 1


def test_workweek_rejects_empty_schedule(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "empty.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','x','admin')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="admin")
    response = client.post("/admin/workweek/", data={}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Select at least one working day" in response.data
    with app.app_context():
        assert get_working_weekdays() == {0, 1, 2, 3, 4}
