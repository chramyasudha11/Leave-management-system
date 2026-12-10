from app import create_app
from app.db import get_db, init_db


def test_rejection_requires_reviewer_comment(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"reject-comment.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(2,1,'2099-01-05','2099-01-05',1,'Trip')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.post("/approvals/1",data={"decision":"rejected","manager_comment":""},follow_redirects=True)
    assert b"Add a comment" in response.data
    with app.app_context():
        assert get_db().execute("SELECT status FROM leave_requests WHERE id=1").fetchone()[0]=="pending"
    client.post("/approvals/1",data={"decision":"rejected","manager_comment":"Team coverage unavailable"})
    with app.app_context():
        row=get_db().execute("SELECT status,manager_comment FROM leave_requests WHERE id=1").fetchone()
        assert row["status"]=="rejected" and row["manager_comment"]=="Team coverage unavailable"
