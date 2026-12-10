import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-development-key")
    DATABASE = os.environ.get("DATABASE_PATH", os.path.join("instance", "leave_management.db"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
