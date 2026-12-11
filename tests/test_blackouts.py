from app import create_app
from app.db import get_db, init_db


def test_admin_can_edit_blackout_period(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"blackout-edit.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO leave_blackout_periods(name,start_date,end_date) VALUES('Close','2027-01-01','2027-01-03')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.post("/admin/blackouts/1/edit",data={"name":"Year end","start_date":"2027-12-20","end_date":"2027-12-31"})
    assert response.status_code==302
    with app.app_context():
        row=get_db().execute("SELECT name,start_date,end_date FROM leave_blackout_periods WHERE id=1").fetchone()
        assert tuple(row)==("Year end","2027-12-20","2027-12-31")


def test_overlapping_blackout_period_is_rejected(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"blackout-overlap.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO leave_blackout_periods(name,start_date,end_date) VALUES('Close','2027-01-01','2027-01-10')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    client.post("/admin/blackouts/",data={"name":"Conflict","start_date":"2027-01-05","end_date":"2027-01-15"})
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_blackout_periods").fetchone()[0]==1
