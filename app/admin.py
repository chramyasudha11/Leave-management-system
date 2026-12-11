from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.get("/employees")
@role_required("admin")
def employees():
    rows = get_db().execute(
        "SELECT id, full_name, email, role, is_active, created_at FROM employees ORDER BY full_name"
    ).fetchall()
    return render_template("admin/employees.html", employees=rows)


@admin_bp.post("/employees/<int:employee_id>")
@role_required("admin")
def update_employee(employee_id):
    role = request.form.get("role", "")
    active = request.form.get("is_active", "0") == "1"
    if role not in ("admin", "manager", "employee"):
        flash("Choose a valid employee role.", "error")
        return redirect(url_for("admin.employees"))
    if employee_id == session["employee_id"] and (not active or role != "admin"):
        flash("You cannot deactivate or demote your own administrator account.", "error")
        return redirect(url_for("admin.employees"))
    db = get_db()
    employee = db.execute("SELECT id FROM employees WHERE id=?", (employee_id,)).fetchone()
    if employee is None:
        flash("Employee account was not found.", "error")
    else:
        db.execute("UPDATE employees SET role=?, is_active=? WHERE id=?", (role, int(active), employee_id))
        db.commit()
        flash("Employee account updated.", "success")
    return redirect(url_for("admin.employees"))
