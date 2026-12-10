from io import BytesIO
from app import create_app
from app.db import get_db, init_db


def test_admin_can_import_holidays_from_csv(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'holiday-import.db')})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        get_db().commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role='admin')
    content=b'holiday_date,name\n2099-01-01,New Year\n2099-12-25,Christmas\n'
    response=client.post('/holidays/import.csv',data={'holiday_file':(BytesIO(content),'holidays.csv')},content_type='multipart/form-data',follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        assert get_db().execute('SELECT COUNT(*) FROM holidays').fetchone()[0]==2


def test_invalid_holiday_csv_is_not_partially_imported(tmp_path):
    app=create_app({'TESTING':True,'SECRET_KEY':'test','DATABASE':str(tmp_path/'holiday-import-invalid.db')})
    with app.app_context():
        init_db()
        get_db().execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        get_db().commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role='admin')
    data=b'holiday_date,name\n2099-01-01,New Year\nnot-a-date,Invalid\n'
    client.post('/holidays/import.csv',data={'holiday_file':(BytesIO(data),'holidays.csv')},content_type='multipart/form-data')
    with app.app_context():
        assert get_db().execute('SELECT COUNT(*) FROM holidays').fetchone()[0]==0
