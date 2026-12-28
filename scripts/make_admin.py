"""Promote an existing user account to 'admin' role.

Usage (from project root or inside backend container):
    python scripts/make_admin.py rislan@gmail.com
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.models.user import User  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/make_admin.py <user-email>")
        sys.exit(1)

    email = sys.argv[1].strip().lower()
    init_db()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            print(f"Error: no user found with email '{email}'. Register first, then retry.")
            sys.exit(1)
        user.role = "admin"
        user.is_active = True
        db.commit()
        print(f"SUCCESS: '{email}' is now an active admin.")


if __name__ == "__main__":
    main()
