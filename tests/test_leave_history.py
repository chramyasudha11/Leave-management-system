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
