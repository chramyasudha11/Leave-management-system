import os
import uuid

from flask import Blueprint, abort, current_app, flash, redirect, request, send_from_directory, session, url_for
from werkzeug.utils import secure_filename

from app.auth import login_required
from app.approvals import can_review_employee
from app.db import get_db

attachments_bp = Blueprint("attachments", __name__)
MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_TYPES = {
    ".pdf": ("application/pdf", lambda data: data.startswith(b"%PDF-")),
    ".png": ("image/png", lambda data: data.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10]))),
    ".jpg": ("image/jpeg", lambda data: data.startswith(bytes([255, 216, 255]))),
    ".jpeg": ("image/jpeg", lambda data: data.startswith(bytes([255, 216, 255]))),
}


def request_for_upload(request_id):
    row = get_db().execute(
        "SELECT id,employee_id FROM leave_requests WHERE id=?", (request_id,)
    ).fetchone()
    if row is None:
        abort(404)
    return row


@attachments_bp.post("/leaves/<int:request_id>/attachments")
@login_required
def upload_attachment(request_id):
    leave = request_for_upload(request_id)
    if leave["employee_id"] != session["employee_id"]:
        abort(403)
    uploaded = request.files.get("document")
    if uploaded is None or not uploaded.filename:
        flash("Choose a PDF, PNG or JPEG document to upload.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    original_name = secure_filename(uploaded.filename)
    extension = os.path.splitext(original_name)[1].lower()
    file_type = ALLOWED_TYPES.get(extension)
    if not original_name or file_type is None:
        flash("Only PDF, PNG and JPEG documents are accepted.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    data = uploaded.stream.read(MAX_FILE_SIZE + 1)
    if not data or len(data) > MAX_FILE_SIZE:
        flash("Documents must be between 1 byte and 5 MB.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    content_type, signature_check = file_type
    if not signature_check(data):
        flash("The file content does not match its document type.", "error")
        return redirect(url_for("leave_history.request_history", request_id=request_id))
    stored_name = uuid.uuid4().hex + extension
    folder = current_app.config["LEAVE_UPLOAD_FOLDER"]
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, stored_name)
    with open(path, "xb") as target:
        target.write(data)
    db = get_db()
    try:
        cursor = db.execute(
            "INSERT INTO leave_request_attachments(leave_request_id,uploaded_by,original_name,stored_name,content_type,file_size) "
            "VALUES(?,?,?,?,?,?)",
            (request_id, session["employee_id"], original_name, stored_name, content_type, len(data)),
        )
        from app.audit import record_event
        record_event(db, session["employee_id"], "leave_document_uploaded", "leave_request", request_id,
                     "Attachment #" + str(cursor.lastrowid) + " uploaded")
        db.commit()
    except Exception:
        db.rollback()
        os.remove(path)
        raise
    flash("Supporting document uploaded.", "success")
    return redirect(url_for("leave_history.request_history", request_id=request_id))


@attachments_bp.get("/leave-attachments/<int:attachment_id>")
@login_required
def download_attachment(attachment_id):
    row = get_db().execute(
        "SELECT a.*,lr.employee_id FROM leave_request_attachments a "
        "JOIN leave_requests lr ON lr.id=a.leave_request_id WHERE a.id=?",
        (attachment_id,),
    ).fetchone()
    if row is None:
        abort(404)
    if row["employee_id"] != session["employee_id"] and not can_review_employee(get_db(), row["employee_id"]):
        abort(403)
    return send_from_directory(
        current_app.config["LEAVE_UPLOAD_FOLDER"], row["stored_name"],
        as_attachment=True, download_name=row["original_name"],
        mimetype=row["content_type"],
    )
