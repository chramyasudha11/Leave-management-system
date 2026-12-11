import importlib
from datetime import timedelta

import config


def test_session_cookie_defaults_are_secure_by_default():
    assert config.Config.SESSION_COOKIE_HTTPONLY is True
    assert config.Config.SESSION_COOKIE_SAMESITE == "Lax"
    assert config.Config.PERMANENT_SESSION_LIFETIME == timedelta(hours=8)


def test_configuration_reads_environment_overrides(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-only-secret")
    monkeypatch.setenv("DATABASE_PATH", "/tmp/leave-management-test.db")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")

    try:
        loaded = importlib.reload(config)
        assert loaded.Config.SECRET_KEY == "test-only-secret"
        assert loaded.Config.DATABASE == "/tmp/leave-management-test.db"
        assert loaded.Config.SESSION_COOKIE_SECURE is True
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_secure_cookie_setting_accepts_common_truthy_values(monkeypatch):
    for value in ("1", "true", "TRUE", "yes", "Yes"):
        monkeypatch.setenv("SESSION_COOKIE_SECURE", value)
        try:
            loaded = importlib.reload(config)
            assert loaded.Config.SESSION_COOKIE_SECURE is True
        finally:
            monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
            importlib.reload(config)


def test_secure_cookie_setting_is_false_for_unrecognized_values(monkeypatch):
    for value in ("", "false", "0", "off", "unexpected"):
        monkeypatch.setenv("SESSION_COOKIE_SECURE", value)
        try:
            loaded = importlib.reload(config)
            assert loaded.Config.SESSION_COOKIE_SECURE is False
        finally:
            monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
            importlib.reload(config)
