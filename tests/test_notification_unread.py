from app import create_app
from app.db import get_db, init_db


def test_mark_all_notifications_read(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"unread.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'One','First')")
        db.execute("INSERT INTO notifications(employee_id,title,message) VALUES(1,'Two','Second')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="employee")
    response=client.post("/notifications/read-all",follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM notifications WHERE is_read=0").fetchone()[0]==0
