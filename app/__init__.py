from flask import Flask, render_template
from app.db import init_app as init_db_app
from app.auth import auth_bp
from app.leaves import leaves_bp
from app.approvals import approvals_bp
from config import Config


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    return app
