from app import create_app
from app.db import get_db, init_db


def test_notification_inbox_filters_unread_and_paginates(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"notification-pages.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        for i in range(30):
            db.execute("INSERT INTO notifications(employee_id,title,message,is_read) VALUES(1,?,?,?)",(f'Notice {i}', 'Message', 0 if i<3 else 1))
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    first=client.get("/notifications/")
    second=client.get("/notifications/?page=2")
    unread=client.get("/notifications/?unread=1")
    assert b"Page 1 of 2" in first.data and b"Page 2 of 2" in second.data
    assert b"Showing 3 of 3 notifications" in unread.data
