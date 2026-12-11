import re
from functools import wraps
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from app.db import get_db

auth_bp = Blueprint("auth", __name__)
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if "employee_id" not in session:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(**kwargs)
    return wrapped_view


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped_view(**kwargs):
            if session.get("role") not in roles:
                flash("You do not have permission to access that page.", "error")
                return redirect(url_for("index"))
            return view(**kwargs)
        return wrapped_view
    return decorator


@auth_bp.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if len(name) < 2:
            flash("Enter your full name.", "error")
        elif not EMAIL_PATTERN.match(email):
            flash("Enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
        else:
            db = get_db()
            try:
                cursor = db.execute(
                    "INSERT INTO employees(full_name, email, password_hash) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password)),
                )
                db.commit()
                session.clear()
                session["employee_id"] = cursor.lastrowid
                session["full_name"] = name
                session["role"] = "employee"
                session.permanent = True
                flash("Your account has been created.", "success")
                return redirect(url_for("index"))
            except Exception as error:
                db.rollback()
                if "UNIQUE" in str(error).upper():
                    flash("An account with this email already exists.", "error")
                else:
                    raise
    return render_template("auth/register.html")


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        employee = get_db().execute(
            "SELECT * FROM employees WHERE email = ? AND is_active = 1", (email,)
        ).fetchone()
        if employee is None or not check_password_hash(employee["password_hash"], password):
            flash("Invalid email or password.", "error")
        else:
            session.clear()
            session["employee_id"] = employee["id"]
            session["full_name"] = employee["full_name"]
            session["role"] = employee["role"]
            session.permanent = True
            flash("Welcome back.", "success")
            return redirect(url_for("index"))
    return render_template("auth/login.html")


@auth_bp.post("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("index"))



@auth_bp.before_app_request
def refresh_authenticated_employee():
    employee_id=session.get("employee_id")
    if employee_id is None:
        return None
    employee=get_db().execute(
        "SELECT id,full_name,role,is_active FROM employees WHERE id=?",
        (employee_id,),
    ).fetchone()
    if employee is None or not employee["is_active"]:
        session.clear()
        flash("Your account is unavailable. Please contact an administrator.","error")
        return redirect(url_for("auth.login"))
    session["full_name"]=employee["full_name"]
    session["role"]=employee["role"]
    return None
