from app import create_app
from app.db import get_db, init_db


def test_read_and_unread_actions_report_missing_or_unchanged_notifications(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "test", "DATABASE": str(tmp_path / "notification-state.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Other','o@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read) VALUES(1,'Read me','Owned notice',0)")
        db.execute("INSERT INTO notifications(employee_id,title,message,is_read) VALUES(2,'Private','Other notice',0)")
        db.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(employee_id=1, role="employee")
    response = client.post("/notifications/1/read", follow_redirects=True)
    assert b"Notification marked as read" in response.data
    response = client.post("/notifications/1/read", follow_redirects=True)
    assert b"already read" in response.data
    response = client.post("/notifications/2/read", follow_redirects=True)
    assert b"not found" in response.data
    response = client.post("/notifications/2/unread", follow_redirects=True)
    assert b"not found" in response.data
