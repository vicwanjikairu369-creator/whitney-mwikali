from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_owner
from ..models import Music
from ..schemas import MusicIn, MusicOut

router = APIRouter(prefix="/api/music", tags=["music"])


@router.get("", response_model=list[MusicOut])
def list_music(db: Session = Depends(get_db)):
    return db.query(Music).order_by(Music.id.desc()).all()


@router.post("", response_model=MusicOut)
def create_music(payload: MusicIn, db: Session = Depends(get_db), _: object = Depends(require_owner)):
    track = Music(**payload.model_dump())
    db.add(track)
    db.commit()
    db.refresh(track)
    return track


@router.delete("/{mid}", status_code=204)
def delete_music(mid: int, db: Session = Depends(get_db), _: object = Depends(require_owner)):
    track = db.get(Music, mid)
    if not track:
        raise HTTPException(404, "Track not found")
    db.delete(track)
    db.commit()
