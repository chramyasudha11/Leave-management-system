from app import create_app
from app.db import get_db, init_db


def test_notification_search_and_unread_filter_are_employee_scoped(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"notification-filter.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('One','one@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Two','two@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read,created_at) VALUES(1,'Approval','Leave approved',0,'2026-12-01 09:00:00')")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read,created_at) VALUES(1,'Reminder','Submit documents',1,'2026-12-02 09:00:00')")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read) VALUES(2,'Approval','Private notice',0)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role="employee")
    response=client.get("/notifications/?q=approval&unread=1")
    assert response.status_code==200
    assert b"Leave approved" in response.data
    assert b"Submit documents" not in response.data
    assert b"Private notice" not in response.data


def test_notification_date_range_filters_results(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"notification-date.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('One','one@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,created_at) VALUES(1,'Earlier','Old notice','2026-11-01 09:00:00')")
        db.execute("INSERT INTO notifications(employee_id,title,message,created_at) VALUES(1,'Current','Current notice','2026-12-05 09:00:00')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role="employee")
    response=client.get("/notifications/?start_date=2026-12-01&end_date=2026-12-31")
    assert response.status_code==200
    assert b"Current notice" in response.data
    assert b"Old notice" not in response.data
