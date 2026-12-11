from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import login_required
from app.db import get_db

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


def add_notification(db, employee_id, title, message, target_url):
    db.execute("INSERT INTO notifications(employee_id,title,message,target_url) VALUES(?,?,?,?)", (employee_id, title, message, target_url))


@notifications_bp.get("/")
@login_required
def inbox():
    db=get_db()
    unread=request.args.get("unread","")=="1"
    clause=" AND is_read=0" if unread else ""
    total=db.execute("SELECT COUNT(*) FROM notifications WHERE employee_id=?"+clause,(session["employee_id"],)).fetchone()[0]
    per_page=25
    pages=max(1,(total+per_page-1)//per_page)
    page=max(1,min(request.args.get("page",1,type=int),pages))
    rows=db.execute("SELECT * FROM notifications WHERE employee_id=?"+clause+" ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",(session["employee_id"],per_page,(page-1)*per_page)).fetchall()
    return render_template("notifications/inbox.html",notifications=rows,page=page,pages=pages,total=total,unread=unread)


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



@notifications_bp.post("/<int:notification_id>/delete")
@login_required
def delete_notification(notification_id):
    db = get_db()
    cursor = db.execute(
        "DELETE FROM notifications WHERE id=? AND employee_id=?",
        (notification_id, session["employee_id"]),
    )
    db.commit()
    if cursor.rowcount:
        flash("Notification deleted.", "success")
    else:
        flash("Notification was not found.", "warning")
    return redirect(url_for("notifications.inbox"))



@notifications_bp.post("/<int:notification_id>/unread")
@login_required
def mark_unread(notification_id):
    db=get_db()
    cursor=db.execute(
        "UPDATE notifications SET is_read=0 WHERE id=? AND employee_id=?",
        (notification_id,session["employee_id"])
    )
    db.commit()
    if cursor.rowcount:
        flash("Notification marked as unread.","success")
    else:
        flash("Notification was not found.","warning")
    return redirect(url_for("notifications.inbox"))
