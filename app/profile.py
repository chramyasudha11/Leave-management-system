import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from app.auth import login_required
from app.db import get_db

profile_bp = Blueprint("profile", __name__, url_prefix="/profile")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@profile_bp.route("/", methods=("GET", "POST"))
@login_required
def edit_profile():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        if len(name) < 2 or not EMAIL_PATTERN.match(email):
            flash("Enter a valid name and email address.", "error")
        else:
            try:
                previous = db.execute("SELECT full_name,email FROM employees WHERE id=?", (session["employee_id"],)).fetchone()
                db.execute("UPDATE employees SET full_name=?, email=? WHERE id=?", (name, email, session["employee_id"]))
                if previous and (previous["full_name"] != name or previous["email"].lower() != email):
                    from app.audit import record_event
                    record_event(db, session["employee_id"], "profile_updated", "employee", session["employee_id"], "Updated personal profile details")
                db.commit()
                session["full_name"] = name
                flash("Your profile has been updated.", "success")
                return redirect(url_for("profile.edit_profile"))
            except Exception as error:
                db.rollback()
                if "UNIQUE" in str(error).upper():
                    flash("That email address is already in use.", "error")
                else:
                    raise
    employee = db.execute("SELECT id, full_name, email FROM employees WHERE id=?", (session["employee_id"],)).fetchone()
    return render_template("profile/edit.html", employee=employee)


@profile_bp.post("/password")
@login_required
def change_password():
    current = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")
    db = get_db()
    employee = db.execute("SELECT password_hash FROM employees WHERE id=?", (session["employee_id"],)).fetchone()
    if employee is None or not check_password_hash(employee["password_hash"], current):
        flash("Your current password is incorrect.", "error")
    elif len(new_password) < 8 or not any(ch.isupper() for ch in new_password) or not any(ch.islower() for ch in new_password) or not any(ch.isdigit() for ch in new_password):
        flash("Use at least 8 characters with an uppercase letter, a lowercase letter and a number.", "error")
    elif new_password != confirm_password:
        flash("The new password and confirmation do not match.", "error")
    elif check_password_hash(employee["password_hash"], new_password):
        flash("Choose a password different from your current password.", "error")
    else:
        db.execute("UPDATE employees SET password_hash=? WHERE id=?", (generate_password_hash(new_password), session["employee_id"]))
        from app.audit import record_event
        record_event(db, session["employee_id"], "password_changed", "employee", session["employee_id"], "Password changed by account owner")
        db.commit()
        flash("Your password has been changed.", "success")
    return redirect(url_for("profile.edit_profile"))
