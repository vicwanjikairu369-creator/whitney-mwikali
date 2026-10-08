from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .database import get_db
from .models import User
from .security import decode_token

bearer = HTTPBearer(auto_error=False)

def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(401, "Not authenticated")
    sub = decode_token(creds.credentials)
    if not sub:
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, int(sub))
    if not user:
        raise HTTPException(401, "User not found")
    return user

def require_owner(user: User = Depends(get_current_user)) -> User:
    if user.role != "me":
        raise HTTPException(403, "Owner only")
    return user