from app import create_app
from app.db import get_db, init_db


def test_employee_can_withdraw_own_pending_request_only(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"withdraw.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other','o@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(1,1,'2099-02-01','2099-02-01',1,'Trip')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    assert client.post("/leaves/1/withdraw").status_code==302
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()[0]=="cancelled"
    with client.session_transaction() as s: s["employee_id"]=2
    client.post("/leaves/1/withdraw")
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()[0]=="cancelled"
