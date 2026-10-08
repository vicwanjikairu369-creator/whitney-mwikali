from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Moment
from ..schemas import MomentIn, MomentOut
from ..deps import get_current_user, require_owner

router = APIRouter(prefix="/api/moments", tags=["moments"])

@router.get("", response_model=list[MomentOut])
def list_moments(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return db.query(Moment).order_by(Moment.date.desc(), Moment.id.desc()).all()

@router.post("", response_model=MomentOut)
def add_moment(payload: MomentIn, db: Session = Depends(get_db), _=Depends(require_owner)):
    m = Moment(**payload.model_dump())
    db.add(m); db.commit(); db.refresh(m)
    return m

@router.delete("/{mid}")
def del_moment(mid: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    m = db.get(Moment, mid)
    if not m: raise HTTPException(404, "Not found")
    db.delete(m); db.commit()
    return {"ok": True}