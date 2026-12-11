from app import create_app
from app.db import get_db, init_db


def test_admin_can_search_pending_approval_queue(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'approval-filter.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Alice Worker','alice@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Bob Worker','bob@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(2,1,'2099-01-05','2099-01-05',1,'Family')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(3,1,'2099-01-06','2099-01-06',1,'Personal')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role='admin')
    response=client.get('/approvals?q=Alice')
    assert b'Alice Worker' in response.data and b'Bob Worker' not in response.data
