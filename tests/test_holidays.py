from datetime import date
from app import create_app
from app.db import get_db, init_db
from app.leaves import business_days


def test_business_days_excludes_weekends_and_company_holidays():
    holidays = {date(2027, 1, 5)}
    assert business_days(date(2027, 1, 4), date(2027, 1, 8), holidays) == 4


def test_admin_can_add_company_holiday(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "holidays.db")})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','admin@example.com','hash','admin')")
        get_db().commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "admin"
    response = client.post("/holidays/", data={"holiday_date":"2027-01-05","name":"Company Day"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM holidays").fetchone()[0] == 1
