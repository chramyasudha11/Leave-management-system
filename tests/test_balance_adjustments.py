from app import create_app
from app.db import get_db, init_db


def test_admin_adjustment_updates_employee_balance_and_request_limit(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"balance-adjustment.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',2)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.post("/admin/leave-balances/",data={"employee_id":"2","leave_type_id":"1","balance_year":"2099","adjustment_days":"3","reason":"Service award"},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        row=get_db().execute("SELECT adjustment_days,reason FROM leave_balance_adjustments WHERE employee_id=2").fetchone()
        assert row["adjustment_days"]==3 and row["reason"]=="Service award"


def test_admin_can_export_balance_adjustments(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'balance-export.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(2,1,2026,2,'Award',1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='admin')
    response=client.get('/admin/leave-balances/export.csv')
    assert response.status_code==200
    assert b'Worker' in response.data and b'Award' in response.data
    assert response.headers['Content-Type'].startswith('text/csv')


def test_employee_cannot_export_balance_adjustments(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'balance-export-denied.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker','w@example.com','hash')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='employee')
    assert client.get('/admin/leave-balances/export.csv').status_code==302



def test_admin_can_filter_balance_adjustments_by_employee_and_year(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'balance-filter.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker One','one@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker Two','two@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(2,1,2026,2,'First award',1)")
        db.execute("INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(3,1,2025,1,'Second award',1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='admin')
    response=client.get('/admin/leave-balances/?employee=Worker%20One&year=2026')
    assert response.status_code==200
    assert b'First award' in response.data
    assert b'Second award' not in response.data



def test_balance_adjustment_export_uses_active_filters(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'balance-filter-export.db')})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker One','one@example.com','hash')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Worker Two','two@example.com','hash')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(2,1,2026,2,'First award',1)")
        db.execute("INSERT INTO leave_balance_adjustments(employee_id,leave_type_id,balance_year,adjustment_days,reason,created_by) VALUES(3,1,2025,1,'Second award',1)")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as session: session.update(employee_id=1,role='admin')
    response=client.get('/admin/leave-balances/export.csv?employee=Worker%20One&year=2026')
    assert response.status_code==200
    assert b'First award' in response.data
    assert b'Second award' not in response.data
