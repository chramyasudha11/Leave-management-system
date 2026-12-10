from io import BytesIO

from app import create_app
from app.db import get_db, init_db


def setup_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "DATABASE": str(tmp_path / "attachments.db"),
        "LEAVE_UPLOAD_FOLDER": str(tmp_path / "private-uploads"),
    })
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Manager','manager@example.com','x','manager')")
        db.execute("INSERT INTO employees(full_name,email,password_hash) VALUES('Employee','employee@example.com','x')")
        db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES('Other Manager','other@example.com','x','manager')")
        db.execute("INSERT INTO leave_types(name,annual_days) VALUES('Annual',20)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team A',1)")
        db.execute("INSERT INTO team_members(team_id,employee_id) VALUES(1,2)")
        db.execute("INSERT INTO teams(name,manager_id) VALUES('Team B',3)")
        db.execute("INSERT INTO leave_requests(employee_id,leave_type_id,start_date,end_date,total_days,reason) VALUES(2,1,'2099-08-10','2099-08-11',2,'Medical appointment')")
        db.commit()
    return app


def login(client, employee_id, role):
    with client.session_transaction() as session:
        session.update(employee_id=employee_id, role=role)


def test_employee_can_upload_and_assigned_manager_can_download_document(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2, "employee")
    uploaded = client.post(
        "/leaves/1/attachments",
        data={"document": (BytesIO(b"%PDF-1.4\nprivate evidence"), "doctor-note.pdf")},
        content_type="multipart/form-data",
    )
    assert uploaded.status_code == 302
    with app.app_context():
        attachment = get_db().execute("SELECT * FROM leave_request_attachments").fetchone()
        assert attachment["content_type"] == "application/pdf"
        attachment_id = attachment["id"]
    manager = app.test_client()
    login(manager, 1, "manager")
    downloaded = manager.get("/leave-attachments/" + str(attachment_id))
    assert downloaded.status_code == 200
    assert downloaded.data.startswith(b"%PDF-1.4")


def test_employee_cannot_upload_to_another_employees_request(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 3, "manager")
    response = client.post(
        "/leaves/1/attachments",
        data={"document": (BytesIO(b"%PDF-1.4\nprivate"), "note.pdf")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 403


def test_unassigned_manager_cannot_download_private_document(tmp_path):
    app = setup_app(tmp_path)
    owner = app.test_client()
    login(owner, 2, "employee")
    owner.post(
        "/leaves/1/attachments",
        data={"document": (BytesIO(b"%PDF-1.4\nprivate"), "note.pdf")},
        content_type="multipart/form-data",
    )
    with app.app_context():
        attachment_id = get_db().execute("SELECT id FROM leave_request_attachments").fetchone()["id"]
    other = app.test_client()
    login(other, 3, "manager")
    assert other.get("/leave-attachments/" + str(attachment_id)).status_code == 403


def test_upload_rejects_unsupported_or_mismatched_file_content(tmp_path):
    app = setup_app(tmp_path)
    client = app.test_client()
    login(client, 2, "employee")
    unsupported = client.post(
        "/leaves/1/attachments",
        data={"document": (BytesIO(b"plain text"), "notes.txt")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Only PDF, PNG and JPEG" in unsupported.data
    mismatched = client.post(
        "/leaves/1/attachments",
        data={"document": (BytesIO(b"not a real pdf"), "fake.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"does not match its document type" in mismatched.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM leave_request_attachments").fetchone()[0] == 0
