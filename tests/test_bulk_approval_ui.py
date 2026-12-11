from app import create_app
from app.db import get_db, init_db


def test_approval_queue_renders_bulk_selection_controls(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"bulk-ui.db")})
    with app.app_context():
        init_db()
        db=get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Admin','a@example.com','hash','admin')")
        db.commit()
    client=app.test_client()
    with client.session_transaction() as s: s.update(employee_id=1,role="admin")
    response=client.get("/approvals")
    assert response.status_code==200
    assert b"bulk-approval-form" in response.data
    assert b"Approve selected" in response.data
