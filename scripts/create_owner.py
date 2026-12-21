from getpass import getpass

from sqlalchemy import select

from app.config import settings
from app.core.security import hash_password
from app.db import models  # Register all model mappings.
from app.db.session import SessionLocal
from app.modules.identity.models import Role, User, UserRole


def main():
    email = input("Owner email: ").strip().lower()
    name = input("Owner full name: ").strip()

    if not email or not name:
        raise SystemExit("Name and email are required.")

    password = getpass("Owner password: ")
    confirmation = getpass("Confirm password: ")

    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    password_hash = hash_password(password)

    with SessionLocal.begin() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            raise SystemExit("Account already exists. No changes made.")

        role = db.scalar(select(Role).where(Role.name == "owner"))
        if role is None:
            role = Role(name="owner", is_system_role=True)
            db.add(role)
            db.flush()

        user = User(
            full_name=name,
            email=email,
            password_hash=password_hash,
            account_status="active",
            email_verified=True,
            is_active=True,
        )
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id))

    print("Owner account created successfully.")


if __name__ == "__main__":
    main()
