from app import create_app
from app.db import get_db, init_db


def test_employee_csv_export_respects_directory_filters(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"employee-export.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager One','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Worker One','w@example.com','hash','employee')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.get("/admin/employees.csv?role=manager")
    assert response.status_code==200 and b"Manager One" in response.data and b"Worker One" not in response.data
    assert "text/csv" in response.headers["Content-Type"]
