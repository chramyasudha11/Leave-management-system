from flask import Blueprint, flash, redirect, render_template, session, url_for
from app.auth import login_required
from app.db import get_db

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


def add_notification(db, employee_id, title, message, target_url):
    db.execute("INSERT INTO notifications(employee_id,title,message,target_url) VALUES(?,?,?,?)", (employee_id, title, message, target_url))


@notifications_bp.get("/")
@login_required
def inbox():
    rows = get_db().execute("SELECT * FROM notifications WHERE employee_id=? ORDER BY created_at DESC LIMIT 100", (session["employee_id"],)).fetchall()
    return render_template("notifications/inbox.html", notifications=rows)


@notifications_bp.post("/read-all")
@login_required
def mark_all_read():
    db=get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE employee_id=? AND is_read=0",(session["employee_id"],))
    db.commit()
    flash("All notifications marked as read.","success")
    return redirect(url_for("notifications.inbox"))


@notifications_bp.post("/<int:notification_id>/read")
@login_required
def mark_read(notification_id):
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE id=? AND employee_id=?", (notification_id, session["employee_id"]))
    db.commit()
    flash("Notification marked as read.", "success")
    return redirect(url_for("notifications.inbox"))
