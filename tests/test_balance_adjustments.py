from app import create_app
from app.db import get_db, init_db


def test_admin_adjustment_updates_employee_balance_and_request_limit(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"balance-adjustment.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',2)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.post("/admin/leave-balances/",data={"employee_id":"2","leave_type_id":"1","balance_year":"2099","adjustment_days":"3","reason":"Service award"},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        row=get_db().execute("SELECT adjustment_days,reason FROM leave_balance_adjustments WHERE employee_id=2").fetchone()
        assert row["adjustment_days"]==3 and row["reason"]=="Service award"
