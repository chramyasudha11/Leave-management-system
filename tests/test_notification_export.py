from app import create_app
from app.db import get_db, init_db


def test_employee_can_export_only_own_filtered_notifications(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'notification-export.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('One','one@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Two','two@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'Approval','Approved leave')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'Reminder','Submit form')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(2,'Private','Other employee')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='employee')
    response=client.get('/notifications/export.csv?q=Approval')
    assert response.status_code==200
    assert response.headers['Content-Type'].startswith('text/csv')
    assert b'Approved leave' in response.data
    assert b'Submit form' not in response.data
    assert b'Other employee' not in response.data


def test_notification_export_requires_login(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'notification-export-auth.db')})
    response=app.test_client().get('/notifications/export.csv')
    assert response.status_code==302


def test_reversed_notification_export_date_range_matches_unfiltered_inbox_behavior(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'notification-export-range.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('One','one@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,created_at) VALUES(1,'Earlier','Earlier notice','2026-01-10 09:00:00')")
        db.execute("INSERT INTO notifications(employee_id,title,message,created_at) VALUES(1,'Later','Later notice','2026-02-10 09:00:00')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='employee')
    response=client.get('/notifications/export.csv?start_date=2026-02-28&end_date=2026-02-01')
    assert response.status_code==200
    assert b'Earlier notice' in response.data
    assert b'Later notice' in response.data
