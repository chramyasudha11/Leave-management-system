from datetime import timedelta
from app import create_app


def test_session_cookie_security_and_expiration_configuration(tmp_path):
    app=create_app({"TESTING":True,"SECRET_KEY":"test","DATABASE":str(tmp_path/"session-config.db"),"SESSION_COOKIE_SECURE":True,"PERMANENT_SESSION_LIFETIME":timedelta(hours=8)})
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"]=="Lax"
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.permanent_session_lifetime==timedelta(hours=8)
