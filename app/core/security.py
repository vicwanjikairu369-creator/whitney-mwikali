from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from app.config import settings

password_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


def hash_password(password: str) -> str:
    if not 12 <= len(password.encode("utf-8")) <= 72:
        raise ValueError("Password must be 12–72 bytes long.")
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_context.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int) -> str:
    if not settings.secret_key:
        raise RuntimeError("SECRET_KEY must be configured.")

    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(
                minutes=settings.access_token_expire_minutes
            ),
            "iss": "zaptruv",
        },
        settings.secret_key,
        algorithm=settings.algorithm,
    )
