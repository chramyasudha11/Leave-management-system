from app import create_app
from app.db import get_db, init_db


def test_manager_can_create_approval_delegation(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"delegation.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','m@example.com','hash','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Delegate','d@example.com','hash')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="manager")
    response=client.post("/approvals/delegation",data={"delegate_id":"2","starts_on":"2099-01-01","ends_on":"2099-01-10"},follow_redirects=True)
    assert response.status_code==200
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM approval_delegations WHERE manager_id=1 AND delegate_id=2").fetchone()[0]==1
