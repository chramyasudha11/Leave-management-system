from app import create_app
from app.db import get_db, init_db


def test_employee_can_view_and_mark_notification_read(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "notice.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','notice@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,target_url) VALUES(1,'Update','Your leave was approved.','/leaves')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "employee"
    response = client.get("/notifications/")
    assert response.status_code == 200
    assert b"Your leave was approved" in response.data
    client.post("/notifications/1/read")
    with app.app_context():
        assert get_db().execute("SELECT is_read FROM notifications WHERE id=1").fetchone()[0] == 1



def test_employee_can_delete_own_notification(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "delete-notice.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','one@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'Private','Own notification')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "employee"
    response = client.post("/notifications/1/delete", follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 0


def test_employee_cannot_delete_another_employees_notification(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "other-notice.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('One','one@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Two','two@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(2,'Private','Other notification')")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["employee_id"] = 1
        session["role"] = "employee"
    client.post("/notifications/1/delete")
    with app.app_context():
        row = get_db().execute("SELECT employee_id FROM notifications WHERE id=1").fetchone()
        assert row["employee_id"] == 2



def test_employee_can_mark_own_notification_unread(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"unread.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','one@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read) VALUES(1,'Read','Already read',1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.post("/notifications/1/unread",follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        assert get_db().execute("SELECT is_read FROM notifications WHERE id=1").fetchone()[0]==0


def test_employee_cannot_mark_another_users_notification_unread(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"unread-owner.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('One','one@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Two','two@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read) VALUES(2,'Private','Other notification',1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    client.post("/notifications/1/unread")
    with app.app_context():
        assert get_db().execute("SELECT is_read FROM notifications WHERE id=1").fetchone()[0]==1
