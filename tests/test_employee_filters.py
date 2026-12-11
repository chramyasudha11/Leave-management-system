from app import create_app
from app.db import get_db, init_db


def test_admin_can_filter_employee_directory_by_role(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"employees.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.get("/admin/employees?role=manager")
    assert response.status_code==200 and b"Manager" in response.data and b"a@example.com" not in response.data
