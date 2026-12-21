from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import get_db
from app.modules.identity.models import User

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login"
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired session.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            issuer="zaptruv",
            options={"require_exp": True, "require_sub": True},
        )
        user_id = int(payload["sub"])
    except (JWTError, ValueError, KeyError):
        raise unauthorized

    user = db.get(User, user_id)

    if (
        user is None
        or not user.is_active
        or not user.email_verified
        or user.account_status != "active"
    ):
        raise unauthorized

    return user


def require_crm_access(
    user: User = Depends(get_current_user),
) -> User:
    roles = {assignment.role.name for assignment in user.roles}

    if not roles.intersection({"owner", "administrator"}):
        raise HTTPException(status_code=403, detail="CRM access denied.")

    return user
