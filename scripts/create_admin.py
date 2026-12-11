"""CLI utility to create an administrator account securely."""

import argparse
import getpass
import sys

from sqlalchemy import or_, select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an EduCore admin user.")
    parser.add_argument("--username", required=True, help="Admin username")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument(
        "--password",
        required=False,
        help="Admin password (prompted securely if omitted)",
    )
    args = parser.parse_args()

    password = args.password or getpass.getpass("Admin password: ")
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.", file=sys.stderr)
        return 1

    username = args.username.strip().lower()
    email = args.email.strip().lower()

    db = SessionLocal()
    try:
        existing = db.scalar(
            select(User).where(or_(User.username == username, User.email == email))
        )
        if existing is not None:
            print(
                f"Error: User with username '{username}' or email '{email}' already exists.",
                file=sys.stderr,
            )
            return 1

        admin = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            student_id=None,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Created admin user '{admin.username}' (user_id={admin.user_id}).")
        return 0
    except Exception as exc:
        db.rollback()
        print(f"Database error: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
