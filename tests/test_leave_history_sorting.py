from app import create_app
from app.db import get_db, init_db


def leave_history_client(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"leave-sort.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','worker@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,created_at) VALUES(1,1,'2099-08-20','2099-08-20',1,'Later leave','2026-01-02 10:00:00')")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason,created_at) VALUES(1,1,'2099-02-10','2099-02-10',1,'Earlier leave','2026-01-01 10:00:00')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role="employee")
    return client


def test_employee_leave_history_can_sort_by_earliest_leave_date(tmp_path):
    client=leave_history_client(tmp_path)
    response=client.get("/leaves?sort=soonest")
    assert response.status_code==200
    assert response.data.index(b"Earlier leave") < response.data.index(b"Later leave")


def test_employee_leave_history_uses_safe_default_for_invalid_sort(tmp_path):
    client=leave_history_client(tmp_path)
    response=client.get("/leaves?sort=unknown")
    assert response.status_code==200
    assert b"Recently submitted" in response.data
