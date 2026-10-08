from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Resume
from ..schemas import ResumeIn, ResumeOut
from ..deps import get_current_user, require_owner

router = APIRouter(prefix="/api/resume", tags=["resume"])

def _get_or_create(db: Session) -> Resume:
    r = db.query(Resume).first()
    if not r:
        r = Resume(summary="", skills=[], experience=[], education=[])
        db.add(r); db.commit(); db.refresh(r)
    return r

@router.get("", response_model=ResumeOut)
def get_resume(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return _get_or_create(db)

@router.put("", response_model=ResumeOut)
def update_resume(payload: ResumeIn, db: Session = Depends(get_db), _=Depends(require_owner)):
    r = _get_or_create(db)
    r.summary = payload.summary
    r.skills = payload.skills
    r.experience = payload.experience
    r.education = payload.education
    db.commit(); db.refresh(r)
    return r