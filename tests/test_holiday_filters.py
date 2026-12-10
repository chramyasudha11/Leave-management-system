from app import create_app
from app.db import get_db, init_db


def test_admin_can_filter_holidays_and_export_matching_rows(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"holiday-filters.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO holidays(holiday_date,name) VALUES('2026-01-01','New Year')")
        db.execute("INSERT INTO holidays(holiday_date,name) VALUES('2027-01-01','New Year Day')")
        db.execute("INSERT INTO holidays(holiday_date,name) VALUES('2027-08-15','Independence Day')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.get("/holidays/?q=New&year=2027")
    assert response.status_code==200
    assert b"New Year Day" in response.data
    assert b"Independence Day" not in response.data
    export=client.get("/holidays/export.csv?q=New&year=2027")
    assert b"New Year Day" in export.data
    assert b"Independence Day" not in export.data
    assert b"2026-01-01" not in export.data
