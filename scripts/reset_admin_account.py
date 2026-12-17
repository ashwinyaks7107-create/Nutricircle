import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=True)

from app import create_app
from app.db import execute, fetch_one


def main():
    parser = argparse.ArgumentParser(
        description="Restore or reset the project administrator account."
    )
    parser.add_argument(
        "--password",
        default="Admin@123",
        help="New administrator password (default: Admin@123)",
    )
    args = parser.parse_args()

    if len(args.password) < 8:
        parser.error("The administrator password must contain at least 8 characters.")

    app = create_app()
    with app.app_context():
        execute(
            "INSERT IGNORE INTO roles (role_name) VALUES (%s)",
            ("Admin",),
        )
        role = fetch_one(
            "SELECT role_id FROM roles WHERE role_name=%s",
            ("Admin",),
        )
        if role is None:
            raise RuntimeError("Could not find or create the Admin role.")

        execute(
            """
            INSERT INTO users (role_id, full_name, email, password_hash, is_active)
            VALUES (%s, %s, %s, %s, TRUE)
            ON DUPLICATE KEY UPDATE
                role_id=VALUES(role_id),
                full_name=VALUES(full_name),
                password_hash=VALUES(password_hash),
                is_active=TRUE
            """,
            (
                role["role_id"],
                "Project Administrator",
                "admin@nutrition.local",
                generate_password_hash(args.password),
            ),
        )

    print("Administrator account restored: admin@nutrition.local")


if __name__ == "__main__":
    main()
