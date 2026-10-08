from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Video
from ..schemas import VideoIn, VideoOut
from ..deps import get_current_user, require_owner

router = APIRouter(prefix="/api/videos", tags=["videos"])

@router.get("", response_model=list[VideoOut])
def list_videos(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return db.query(Video).order_by(Video.id.desc()).all()

@router.post("", response_model=VideoOut)
def add_video(payload: VideoIn, db: Session = Depends(get_db), _=Depends(require_owner)):
    v = Video(**payload.model_dump())
    db.add(v); db.commit(); db.refresh(v)
    return v

@router.delete("/{vid}")
def del_video(vid: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    v = db.get(Video, vid)
    if not v: raise HTTPException(404, "Not found")
    db.delete(v); db.commit()
    return {"ok": True}