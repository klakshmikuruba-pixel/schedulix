"""Create or update an Administrator user account in the local SQLite database."""
import argparse
import getpass
import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import hash_password  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.services.audit_service import record_audit_log  # noqa: E402


def create_or_update_admin(email: str, full_name: str, password: str) -> None:
    norm_email = email.strip().lower()
    if not norm_email or "@" not in norm_email:
        raise ValueError("A valid email address is required.")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == norm_email).first()
        if user:
            user.full_name = full_name.strip()
            user.role = "admin"
            user.password_hash = hash_password(password)
            user.is_active = True
            action = "Updated"
        else:
            user = User(
                email=norm_email,
                full_name=full_name.strip(),
                password_hash=hash_password(password),
                role="admin",
                faculty_id=None,
                is_active=True,
            )
            db.add(user)
            db.flush()
            action = "Created"

        record_audit_log(
            db,
            entity_type="user",
            entity_id=user.id,
            action="admin_provision",
            actor="cli",
            summary=f"{action} administrator account {norm_email}",
        )
        db.commit()
        print(f"{action} administrator account: {norm_email} (id={user.id})")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update a Schedulix administrator account.")
    parser.add_argument("--email", default=os.getenv("SCHEDULIX_ADMIN_EMAIL", ""))
    parser.add_argument("--name", default=os.getenv("SCHEDULIX_ADMIN_NAME", "System Administrator"))
    parser.add_argument("--password", default=os.getenv("SCHEDULIX_ADMIN_PASSWORD", ""))
    args = parser.parse_args()

    email = args.email or input("Administrator email: ").strip()
    password = args.password or getpass.getpass("Administrator password (min 6 chars): ")
    create_or_update_admin(email, args.name, password)


if __name__ == "__main__":
    main()
