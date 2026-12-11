from app import create_app
from app.db import get_db, init_db


def test_admin_can_edit_and_delete_company_holiday(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"holiday-edit.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO holidays(holiday_date,name) VALUES('2099-01-01','Old holiday')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    assert client.post("/holidays/1/edit",data={"holiday_date":"2099-01-02","name":"Updated holiday"}).status_code==302
    with app.app_context():
        assert get_db().execute("SELECT name FROM holidays WHERE id=1").fetchone()[0]=="Updated holiday"
    assert client.post("/holidays/1/delete").status_code==302
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM holidays").fetchone()[0]==0
