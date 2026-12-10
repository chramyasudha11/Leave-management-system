from app import create_app
from app.db import get_db, init_db


def test_employee_can_view_own_leave_decision_history(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"history.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status,reviewed_by,reviewed_at,manager_comment) VALUES(1,1,'2099-01-05','2099-01-05',1,'Family','rejected',2,'2098-12-01 10:00:00','Insufficient coverage')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.get("/leaves/1/history")
    assert response.status_code==200 and b"Insufficient coverage" in response.data
    assert client.get("/leaves/1/history").status_code==200
    with client.session_transaction() as s: s["employee_id"]=2
    assert client.get("/leaves/1/history").status_code==404



def test_employee_can_export_only_own_leave_history(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"history-export.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other','o@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2099-01-05','2099-01-05',1,'My trip','approved')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(2,1,'2099-02-05','2099-02-05',1,'Private trip','pending')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.get("/leaves/my-history.csv")
    assert response.status_code==200
    assert "text/csv" in response.headers["Content-Type"]
    assert b"My trip" in response.data
    assert b"Private trip" not in response.data
    assert "attachment" in response.headers["Content-Disposition"]


def test_leave_history_export_requires_login(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"history-export-auth.db")})
    with app.app_context(): init_db()
    response=app.test_client().get("/leaves/my-history.csv")
    assert response.status_code==302



def test_leave_list_links_to_request_decision_history(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'history-link.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,status) VALUES(1,1,'2099-01-05','2099-01-05',1,'Family','pending')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='employee')
    response=client.get('/leaves')
    assert response.status_code==200
    assert b'/leaves/1/history' in response.data
    details=client.get('/leaves/1/history')
    assert details.status_code==200
    assert b'Family' in details.data
