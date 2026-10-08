from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
import httpx
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User
from ..schemas import RegisterIn, LoginIn, GoogleCredentialIn, TokenOut, UserOut
from ..security import hash_password, verify_password, create_access_token
from ..config import settings
from ..deps import get_current_user
from ..mailer import send_owner_email

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/register", response_model=TokenOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if payload.role not in ("friend", "official", "me"):
        raise HTTPException(400, "Invalid role")
    if payload.role == "me" and payload.passcode != settings.owner_passcode:
        raise HTTPException(403, "Incorrect owner passcode")
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(409, "That email is already registered")
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        dob=payload.dob or "",
        phone=payload.phone or "",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "That email is already registered") from exc
    db.refresh(user)
    send_owner_email("New user signed up", f"New user signed up: {user.name} ({user.role})")
    token = create_access_token(str(user.id))
    return TokenOut(access_token=token, user=UserOut.model_validate(user))

@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    token = create_access_token(str(user.id))
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/google", response_model=TokenOut)
async def google_login(payload: GoogleCredentialIn, db: Session = Depends(get_db)):
    if not settings.google_client_id:
        raise HTTPException(503, "Google sign-in is not configured yet.")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": payload.credential},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Could not verify Google sign-in. Please try again.") from exc
    if response.status_code != 200:
        raise HTTPException(401, "Google sign-in could not be verified.")

    claims = response.json()
    if claims.get("aud") != settings.google_client_id or claims.get("email_verified") not in (True, "true"):
        raise HTTPException(401, "Google account verification failed.")
    email = str(claims.get("email", "")).strip().lower()
    name = str(claims.get("name", "")).strip()[:120]
    if not email or not name:
        raise HTTPException(401, "Google did not provide a verified name and email.")

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(
            name=name,
            email=email,
            password_hash="",
            role="friend",
            dob="",
            phone="",
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            user = db.query(User).filter(User.email == email).first()
            if not user:
                raise HTTPException(409, "Could not create account for this Google email.")
        db.refresh(user)
    token = create_access_token(str(user.id))
    return TokenOut(access_token=token, user=UserOut.model_validate(user))

@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user