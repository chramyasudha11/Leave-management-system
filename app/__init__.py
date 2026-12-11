import click
import os
from flask import Flask, redirect, render_template, session, url_for
from werkzeug.security import generate_password_hash
from config import Config
from app.db import get_db, init_app as init_db_app
from app.auth import auth_bp
from app.leaves import leaves_bp
from app.approvals import approvals_bp
from app.dashboard import dashboard_bp
from app.admin import admin_bp
from app.profile import profile_bp
from app.cancellations import cancellations_bp
from app.manager_dashboard import manager_dashboard_bp
from app.notifications import notifications_bp
from app.holidays import holidays_bp
from app.audit import audit_bp
from app.reports import reports_bp
from app.teams import teams_bp
from app.delegations import delegations_bp
from app.calendar import calendar_bp
from app.leave_edits import leave_edits_bp
from app.bulk_approvals import bulk_approvals_bp
from app.leave_policy_status import leave_policy_status_bp
from app.analytics import analytics_bp
from app.blackouts import blackouts_bp
from app.leave_history import history_bp
from app.withdraw import withdraw_bp
from app.team_calendar import team_calendar_bp
from app.balances import balances_bp
from app.balance_overview import balance_overview_bp
from app.carry_forward import carry_forward_bp
from app.escalations import escalations_bp
from app.targeted_blackouts import targeted_blackouts_bp
from app.cancellation_requests import cancellation_requests_bp
from app.leave_comments import leave_comments_bp
from app.workweek import workweek_bp
from app.attachments import attachments_bp
from app.handovers import handovers_bp


def create_app(test_config=None):
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_object(Config)
    app.config.setdefault("LEAVE_UPLOAD_FOLDER", os.path.join(app.instance_path, "leave_uploads"))
    app.config.setdefault("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    if test_config:
        app.config.update(test_config)
    init_db_app(app)
    for blueprint in (auth_bp, leaves_bp, approvals_bp, dashboard_bp, admin_bp, profile_bp, cancellations_bp, manager_dashboard_bp, notifications_bp, holidays_bp, audit_bp, reports_bp, teams_bp, delegations_bp, calendar_bp, leave_edits_bp, bulk_approvals_bp, leave_policy_status_bp, analytics_bp, blackouts_bp, history_bp, withdraw_bp, team_calendar_bp, balances_bp, balance_overview_bp, cancellation_requests_bp, carry_forward_bp, escalations_bp, targeted_blackouts_bp, leave_comments_bp, workweek_bp, attachments_bp, handovers_bp):
        app.register_blueprint(blueprint)

    @app.cli.command("create-admin")
    @click.argument("full_name")
    @click.argument("email")
    @click.password_option()
    def create_admin(full_name, email, password):
        """Create an administrator account from the command line."""
        normalized_email = email.strip().lower()
        if not full_name.strip() or "@" not in normalized_email or len(password) < 8:
            raise click.ClickException("Provide a name, valid email and password of at least 8 characters.")
        with app.app_context():
            db = get_db()
            if db.execute("SELECT id FROM employees WHERE email=?", (normalized_email,)).fetchone():
                raise click.ClickException("An account with that email already exists.")
            db.execute("INSERT INTO employees(full_name,email,password_hash,role) VALUES(?,?,?, 'admin')", (full_name.strip(), normalized_email, generate_password_hash(password)))
            db.commit()
        click.echo("Administrator account created.")

    @app.context_processor
    def inject_notification_count():
        if session.get("employee_id"):
            count = get_db().execute("SELECT COUNT(*) FROM notifications WHERE employee_id=? AND is_read=0", (session["employee_id"],)).fetchone()[0]
            return {"unread_notification_count": count}
        return {"unread_notification_count": 0}

    @app.get("/")
    def index():
        if session.get("employee_id"):
            return redirect(url_for("dashboard.employee_dashboard"))
        return render_template("index.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}, 200
    return app
