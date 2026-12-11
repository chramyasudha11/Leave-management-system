import csv
import io
from flask import Blueprint, flash, make_response, redirect, render_template, request, session, url_for
from app.auth import role_required
from app.db import get_db

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.get("/employees")
@role_required("admin")
def employees():
    db=get_db()
    query=request.args.get("q","").strip()
    role=request.args.get("role","").strip()
    status=request.args.get("status","").strip()
    clauses=[]
    params=[]
    if query:
        clauses.append("(full_name LIKE ? OR email LIKE ?)")
        params.extend(["%"+query+"%","%"+query+"%"])
    if role in ("admin","manager","employee"):
        clauses.append("role=?")
        params.append(role)
    if status in ("active","inactive"):
        clauses.append("is_active=?")
        params.append(1 if status=="active" else 0)
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    total=db.execute("SELECT COUNT(*) FROM employees"+where,params).fetchone()[0]
    per_page=20
    page=max(1,request.args.get("page",1,type=int))
    pages=max(1,(total+per_page-1)//per_page)
    page=min(page,pages)
    rows=db.execute("SELECT id,full_name,email,role,is_active,created_at FROM employees"+where+" ORDER BY full_name LIMIT ? OFFSET ?",params+[per_page,(page-1)*per_page]).fetchall()
    return render_template("admin/employees.html",employees=rows,page=page,pages=pages,total=total)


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



@admin_bp.get("/employees.csv")
@role_required("admin")
def export_employees():
    query=request.args.get("q","").strip()
    role=request.args.get("role","").strip()
    status=request.args.get("status","").strip()
    clauses=[]
    params=[]
    if query:
        clauses.append("(full_name LIKE ? OR email LIKE ?)")
        params.extend(["%"+query+"%","%"+query+"%"])
    if role in ("admin","manager","employee"):
        clauses.append("role=?")
        params.append(role)
    if status in ("active","inactive"):
        clauses.append("is_active=?")
        params.append(1 if status=="active" else 0)
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    rows=get_db().execute("SELECT id,full_name,email,role,is_active,created_at FROM employees"+where+" ORDER BY full_name",params).fetchall()
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["Employee ID","Full name","Email","Role","Status","Created at"])
    def safe_csv_cell(value):
        text = str(value if value is not None else "")
        if text.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
            return "'" + text
        return text
    for row in rows:
        writer.writerow([row["id"],safe_csv_cell(row["full_name"]),safe_csv_cell(row["email"]),safe_csv_cell(row["role"]),"Active" if row["is_active"] else "Inactive",row["created_at"]])
    response=make_response(output.getvalue())
    response.headers["Content-Type"]="text/csv; charset=utf-8"
    response.headers["Content-Disposition"]="attachment; filename=employee-directory.csv"
    return response
