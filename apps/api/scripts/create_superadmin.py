"""Create (or reset) the platform super admin from SUPERADMIN_EMAIL / SUPERADMIN_PASSWORD.

.venv/bin/python -m scripts.create_superadmin
"""

import sys

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select

import app.db_models  # noqa: F401  (register every mapper before using the ORM standalone)
from app.common.enums import Role
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.modules.users.models import User


def main() -> int:
    s = get_settings()
    if not s.superadmin_email or not s.superadmin_password:
        print("Set SUPERADMIN_EMAIL and SUPERADMIN_PASSWORD", file=sys.stderr)
        return 1
    try:
        # Same validation as the login endpoint, so the account can actually sign in.
        validate_email(s.superadmin_email, check_deliverability=False)
    except EmailNotValidError as exc:
        print(f"SUPERADMIN_EMAIL is not a valid login email: {exc}", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == s.superadmin_email))
        if user is None:
            user = User(
                organization_id=None,
                email=s.superadmin_email,
                full_name="Platform Admin",
                role=Role.SUPER_ADMIN.value,
                password_hash=hash_password(s.superadmin_password),
                must_change_password=False,
            )
            db.add(user)
            action = "created"
        else:
            if user.role != Role.SUPER_ADMIN.value:
                print(
                    f"{s.superadmin_email} exists with role {user.role}; refusing", file=sys.stderr
                )
                return 1
            user.password_hash = hash_password(s.superadmin_password)
            action = "password reset"
        db.commit()
    print(f"Super admin {s.superadmin_email}: {action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
