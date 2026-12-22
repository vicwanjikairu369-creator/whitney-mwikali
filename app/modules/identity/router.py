import hashlib
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from jose import jwt, JWTError
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm

from app.config import settings
from app.core.security import hash_password, verify_password, create_access_token
from app.core.permissions import get_current_user
from app.db.session import get_db, engine
from app.modules.identity.models import User
from app.modules.identity.auth_tokens import AuthToken
from app.modules.identity.email_service import send_account_email

logger = logging.getLogger("zaptruv.auth")
router = APIRouter(prefix="/auth", tags=["Authentication"])

# Create only this new table if it does not exist.
# This does not alter or recreate any existing application tables.
AuthToken.__table__.create(bind=engine, checkfirst=True)

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://127.0.0.1:8000").rstrip("/")
TOKEN_TTL_MINUTES = 30
RESET_TTL_MINUTES = 30


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=12, max_length=72)


class EmailRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=300)
    password: str = Field(min_length=12, max_length=72)


class GoogleCodeRequest(BaseModel):
    code: str
    state: str


def utc_now():
    return datetime.now(timezone.utc)


def digest_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_action_token(
    db: Session,
    user: User,
    purpose: str,
    minutes: int,
) -> str:
    raw_token = secrets.token_urlsafe(40)
    record = AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=digest_token(raw_token),
        expires_at=utc_now() + timedelta(minutes=minutes),
    )
    db.add(record)
    db.commit()
    return raw_token


def consume_action_token(
    db: Session,
    raw_token: str,
    purpose: str,
):
    record = db.query(AuthToken).filter(
        AuthToken.token_hash == digest_token(raw_token),
        AuthToken.purpose == purpose,
        AuthToken.used_at.is_(None),
        AuthToken.expires_at > utc_now(),
    ).first()

    if record is None:
        raise HTTPException(400, "This link is invalid or has expired.")

    record.used_at = utc_now()
    db.commit()
    return record


def create_user_session(user: User):
    return {
        "access_token": create_access_token(str(user.id)),
        "token_type": "bearer",
    }


@router.post("/register", status_code=202)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        # Do not disclose whether an email address already has an account.
        return {
            "message": (
                "If this address can be registered, verification instructions "
                "will be sent."
            )
        }

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        account_status="pending_verification",
        email_verified=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = issue_action_token(
        db, user, "email_verification", TOKEN_TTL_MINUTES * 24
    )
    link = f"{FRONTEND_URL}/verify-email?{urlencode({'token': token})}"

    delivered = send_account_email(
        email,
        "Verify your ZAPTRUV account",
        (
            f"Hello {user.full_name},\n\n"
            "Please verify your ZAPTRUV account using this link:\n"
            f"{link}\n\n"
            "This link expires in 24 hours. If you did not create this "
            "account, you can ignore this email."
        ),
    )

    return {
        "message": (
            "Your account has been created. Check your email for the "
            "verification link."
            if delivered
            else
            "Your account has been created, but email delivery is not "
            "configured. In local development, check the application "
            "terminal for the verification link."
        )
    }


@router.post("/verify-email")
def verify_email(payload: EmailRequest, db: Session = Depends(get_db)):
    # Kept for compatibility with clients that may submit an email.
    # Actual verification requires the one-time token endpoint below.
    raise HTTPException(
        400,
        "A verification link is required. Open the link sent to your email.",
    )


@router.get("/verify")
def verify_email_token(token: str, db: Session = Depends(get_db)):
    record = consume_action_token(db, token, "email_verification")
    user = db.get(User, record.user_id)

    if user is None or not user.is_active:
        raise HTTPException(400, "This account cannot be verified.")

    user.email_verified = True
    user.account_status = "active"
    db.commit()

    return RedirectResponse(
        f"{FRONTEND_URL}/login?verified=1",
        status_code=303,
    )


@router.post("/login")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form.username.strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if (
        user is None
        or not user.password_hash
        or not verify_password(form.password, user.password_hash)
        or not user.is_active
        or not user.email_verified
        or user.account_status != "active"
    ):
        raise HTTPException(
            401,
            "Invalid credentials, or your email address has not been verified.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user.last_login_at = utc_now()
    db.commit()
    return create_user_session(user)


@router.post("/forgot-password", status_code=202)
def forgot_password(
    payload: EmailRequest,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()
    user = db.query(User).filter(
        User.email == email,
        User.is_active.is_(True),
        User.email_verified.is_(True),
        User.account_status == "active",
    ).first()

    if user:
        token = issue_action_token(
            db, user, "password_reset", RESET_TTL_MINUTES
        )
        link = f"{FRONTEND_URL}/reset-password?{urlencode({'token': token})}"
        send_account_email(
            email,
            "Reset your ZAPTRUV password",
            (
                "A password reset was requested for your ZAPTRUV account.\n\n"
                f"Use this link within 30 minutes:\n{link}\n\n"
                "If you did not request this, ignore this email."
            ),
        )

    return {
        "message": (
            "If an active account exists for that address, password "
            "recovery instructions will be sent."
        )
    }


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    record = consume_action_token(db, payload.token, "password_reset")
    user = db.get(User, record.user_id)

    if user is None or not user.is_active:
        raise HTTPException(400, "This account cannot be updated.")

    user.password_hash = hash_password(payload.password)

    # Revoke all other outstanding password-reset links for this account.
    db.query(AuthToken).filter(
        AuthToken.user_id == user.id,
        AuthToken.purpose == "password_reset",
        AuthToken.used_at.is_(None),
    ).update({"used_at": utc_now()}, synchronize_session=False)

    db.commit()
    return {"message": "Your password has been updated. You can now sign in."}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "roles": [role.name for role in user.roles],
    }


@router.get("/google/start")
def google_start():
    client_id = os.getenv("GOOGLE_CLIENT_ID", settings.google_client_id).strip()
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "").strip()

    if not client_id or not redirect_uri:
        raise HTTPException(
            503,
            "Google sign-in is not configured yet. Configure GOOGLE_CLIENT_ID "
            "and GOOGLE_REDIRECT_URI to enable it.",
        )

    state_payload = {
        "nonce": secrets.token_urlsafe(24),
        "exp": utc_now() + timedelta(minutes=10),
    }
    state = jwt.encode(state_payload, settings.secret_key, algorithm=settings.algorithm)

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return RedirectResponse(
        "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params),
        status_code=302,
    )


@router.get("/google/callback")
async def google_callback(
    code: str,
    state: str,
    db: Session = Depends(get_db),
):
    client_id = os.getenv("GOOGLE_CLIENT_ID", settings.google_client_id).strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "").strip()

    if not client_id or not client_secret or not redirect_uri:
        raise HTTPException(503, "Google sign-in is not fully configured.")

    try:
        state_data = jwt.decode(
            state, settings.secret_key, algorithms=[settings.algorithm]
        )
        if not state_data.get("nonce"):
            raise JWTError("Missing state nonce")
    except JWTError:
        raise HTTPException(400, "Invalid or expired Google sign-in state.")

    async with httpx.AsyncClient(timeout=15) as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )

        if token_response.status_code != 200:
            raise HTTPException(400, "Google sign-in could not be completed.")

        google_access_token = token_response.json().get("access_token")
        if not google_access_token:
            raise HTTPException(400, "Google did not return an access token.")

        profile_response = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {google_access_token}"},
        )

    if profile_response.status_code != 200:
        raise HTTPException(400, "Could not retrieve your Google account.")

    profile = profile_response.json()
    email = str(profile.get("email", "")).strip().lower()
    full_name = str(profile.get("name", "")).strip()
    email_verified = profile.get("verified_email") is True

    if not email or not email_verified:
        raise HTTPException(400, "Google must provide a verified email address.")

    user = db.query(User).filter(User.email == email).first()

    if user is None:
        user = User(
            full_name=full_name or email.split("@")[0],
            email=email,
            password_hash=None,
            account_status="active",
            email_verified=True,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    elif not user.is_active:
        raise HTTPException(403, "This account is inactive.")
    else:
        user.email_verified = True
        user.account_status = "active"
        db.commit()

    access_token = create_access_token(str(user.id))
    return RedirectResponse(
        f"{FRONTEND_URL}/login#access_token={access_token}",
        status_code=303,
    )


@router.post("/logout")
def logout():
    # Access tokens are short-lived bearer tokens. The browser removes its
    # local session token on logout; server-side revocation is not yet enabled.
    return {"message": "Signed out. Remove the local session token."}
