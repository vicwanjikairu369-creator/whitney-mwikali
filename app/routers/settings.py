from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import SiteSetting, User
from ..deps import get_current_user, require_owner

router = APIRouter(prefix="/api/settings", tags=["settings"])

def _all(db):
    return {s.key: s.value for s in db.query(SiteSetting).all()}

@router.get("")
def get_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    values = _all(db)
    if user.role != "me":
        values.pop("assistant_profile", None)
    return values

@router.put("")
def put_settings(payload: dict, db: Session = Depends(get_db), _=Depends(require_owner)):
    for k, v in payload.items():
        if k not in {"heroVideo", "heroPoster", "media_kit_press", "media_kit_headshots"}:
            continue
        if not isinstance(v, (str, int, float, bool)):
            continue
        value = str(v)[:10000]
        s = db.query(SiteSetting).filter(SiteSetting.key == k).first()
        if s: s.value = value
        else: db.add(SiteSetting(key=k, value=value))
    db.commit()
    return _all(db)