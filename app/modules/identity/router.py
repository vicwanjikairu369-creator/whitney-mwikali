from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.modules.identity.models import User

router = APIRouter(prefix="/auth", tags=["Identity"])


@router.post("/login")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form.username.strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if (
        user is None
        or not user.password_hash
        or not verify_password(form.password, user.password_hash)
        or not user.is_active
        or not user.email_verified
        or user.account_status != "active"
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials or inactive account.",
        )

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
    }


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "roles": [item.role.name for item in user.roles],
    }
