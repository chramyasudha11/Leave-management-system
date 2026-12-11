from app import create_app
from app.db import get_db, init_db


def test_employee_directory_paginates_results(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"pagination.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        for i in range(25):
            db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES(?,?,?)",(f'Worker {i:02d}',f'w{i}@example.com','hash'))
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    first=client.get("/admin/employees")
    second=client.get("/admin/employees?page=2")
    assert b"Page 1 of 2" in first.data and b"Page 2 of 2" in second.data
    assert b"Worker 00" in first.data and b"Worker 24" in second.data
