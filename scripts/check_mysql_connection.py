import sys
from pathlib import Path

import mysql.connector
from flask import Flask
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=True)

from app.config import Config
from app.db import close_db, init_db, validate_mysql_database


def main():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.teardown_appcontext(close_db)
    try:
        init_db(app)
        validate_mysql_database(app)
    except mysql.connector.Error as error:
        error_code = getattr(error, "errno", None) or type(error).__name__
        raise SystemExit(
            f"MySQL validation failed ({error_code}). Check the server, configured "
            "database, credentials, port, and user permissions."
        ) from None
    except RuntimeError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
