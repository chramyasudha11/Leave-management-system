from datetime import date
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
    search=request.args.get("q","").strip()[:100]
    start_raw=request.args.get("start_date","").strip()
    end_raw=request.args.get("end_date","").strip()
    clauses=["employee_id=?"]
    params=[session["employee_id"]]
    if unread:
        clauses.append("is_read=0")
    if search:
        clauses.append("(title LIKE ? OR message LIKE ?)")
        params.extend(["%"+search+"%","%"+search+"%"])
    try:
        start_date=date.fromisoformat(start_raw) if start_raw else None
        end_date=date.fromisoformat(end_raw) if end_raw else None
    except ValueError:
        start_date=end_date=None
        start_raw=end_raw=""
    if start_date and end_date and start_date>end_date:
        start_date=end_date=None
        start_raw=end_raw=""
    if start_date:
        clauses.append("date(created_at)>=date(?)")
        params.append(start_date.isoformat())
    if end_date:
        clauses.append("date(created_at)<=date(?)")
        params.append(end_date.isoformat())
    where=" WHERE "+" AND ".join(clauses)
    total=db.execute("SELECT COUNT(*) FROM notifications"+where,params).fetchone()[0]
    per_page=25
    pages=max(1,(total+per_page-1)//per_page)
    page=max(1,min(request.args.get("page",1,type=int),pages))
    rows=db.execute("SELECT * FROM notifications"+where+" ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",params+[per_page,(page-1)*per_page]).fetchall()
    return render_template("notifications/inbox.html",notifications=rows,page=page,pages=pages,total=total,unread=unread,search=search,start_date=start_raw,end_date=end_raw)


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
    cursor = db.execute("UPDATE notifications SET is_read=1 WHERE id=? AND employee_id=? AND is_read=0", (notification_id, session["employee_id"]))
    db.commit()
    if cursor.rowcount:
        flash("Notification marked as read.", "success")
    else:
        flash("Notification was not found or is already read.", "warning")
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
        "UPDATE notifications SET is_read=0 WHERE id=? AND employee_id=? AND is_read=1",
        (notification_id,session["employee_id"])
    )
    db.commit()
    if cursor.rowcount:
        flash("Notification marked as unread.","success")
    else:
        flash("Notification was not found or is already unread.","warning")
    return redirect(url_for("notifications.inbox"))


@notifications_bp.get('/export.csv')
@login_required
def export_notifications():
    import csv
    import io
    from flask import make_response
    unread=request.args.get('unread','')=='1'
    search=request.args.get('q','').strip()[:100]
    clauses=['employee_id=?']
    params=[session['employee_id']]
    if unread:
        clauses.append('is_read=0')
    if search:
        clauses.append('(title LIKE ? OR message LIKE ?)')
        params.extend(['%'+search+'%','%'+search+'%'])
    start_raw=request.args.get('start_date','').strip()
    end_raw=request.args.get('end_date','').strip()
    try:
        start_date=date.fromisoformat(start_raw) if start_raw else None
        end_date=date.fromisoformat(end_raw) if end_raw else None
    except ValueError:
        start_date=end_date=None
    if start_date and end_date and start_date>end_date:
        start_date=end_date=None
    if start_date:
        clauses.append('date(created_at)>=date(?)')
        params.append(start_date.isoformat())
    if end_date:
        clauses.append('date(created_at)<=date(?)')
        params.append(end_date.isoformat())
    rows=get_db().execute('SELECT title,message,is_read,created_at,target_url FROM notifications WHERE '+' AND '.join(clauses)+' ORDER BY created_at DESC,id DESC',params).fetchall()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(['Title','Message','Read','Created at','Target URL'])
    def safe_csv_cell(value):
        text = str(value if value is not None else "")
        if text.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            return "'" + text
        return text
    for row in rows:
        writer.writerow([safe_csv_cell(row['title']),safe_csv_cell(row['message']),'Yes' if row['is_read'] else 'No',row['created_at'],safe_csv_cell(row['target_url'])])
    response=make_response(output.getvalue())
    response.headers['Content-Type']='text/csv; charset=utf-8'
    response.headers['Content-Disposition']='attachment; filename=my-notifications.csv'
    return response


@notifications_bp.post("/delete-selected")
@login_required
def delete_selected_notifications():
    raw_ids=request.form.getlist("notification_ids")
    ids=sorted({int(value) for value in raw_ids if value.isdigit() and int(value)>0})
    if not ids:
        flash("Select at least one notification to delete.","warning")
        return redirect(url_for("notifications.inbox"))
    placeholders=",".join("?" for _ in ids)
    db=get_db()
    cursor=db.execute(
        "DELETE FROM notifications WHERE employee_id=? AND id IN ("+placeholders+")",
        [session["employee_id"]]+ids
    )
    db.commit()
    flash(str(cursor.rowcount)+" notification(s) deleted.","success")
    return redirect(url_for("notifications.inbox"))
