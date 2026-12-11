from app import create_app
from app.db import get_db, init_db


def notification_client(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"bulk-notifications.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('First','first@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Second','second@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'One','First notification')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'Two','Second notification')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(2,'Private','Other user notification')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role="employee")
    return app,client


def test_employee_can_bulk_delete_selected_own_notifications(tmp_path):
    app,client=notification_client(tmp_path)
    response=client.post("/notifications/delete-selected",data={"notification_ids":["1","2"]},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        rows=get_db().execute("SELECT employee_id,title FROM notifications").fetchall()
        assert len(rows)==1 and rows[0]["employee_id"]==2


def test_bulk_delete_does_not_delete_other_employees_notifications(tmp_path):
    app,client=notification_client(tmp_path)
    client.post("/notifications/delete-selected",data={"notification_ids":["3"]})
    with app.app_context():
        row=get_db().execute("SELECT employee_id,title FROM notifications WHERE id=3").fetchone()
        assert row["employee_id"]==2 and row["title"]=="Private"


def test_bulk_delete_ignores_invalid_ids_and_handles_empty_selection(tmp_path):
    app,client=notification_client(tmp_path)
    response=client.post("/notifications/delete-selected",data={"notification_ids":["abc","-2"]},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM notifications").fetchone()[0]==3
