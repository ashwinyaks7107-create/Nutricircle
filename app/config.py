import os


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "development-only-change-me")
    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1").strip()
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root").strip()
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "nutrition").strip()
    MYSQL_CONNECTION_TIMEOUT = int(os.getenv("MYSQL_CONNECTION_TIMEOUT", "10"))