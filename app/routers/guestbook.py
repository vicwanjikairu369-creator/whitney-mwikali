from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_owner
from ..models import GuestbookEntry, User
from ..schemas import GuestbookIn, GuestbookOut

router = APIRouter(prefix="/api/guestbook", tags=["guestbook"])


@router.get("", response_model=list[GuestbookOut])
def list_entries(db: Session = Depends(get_db)):
    return db.query(GuestbookEntry).filter(GuestbookEntry.hidden.is_(False)).order_by(
        GuestbookEntry.created_at.desc()
    ).limit(100).all()


@router.post("", response_model=GuestbookOut)
def add_entry(payload: GuestbookIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = GuestbookEntry(user_id=user.id, name=user.name, message=payload.message.strip())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/{entry_id}", response_model=GuestbookOut)
def toggle_hidden(entry_id: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    row = db.get(GuestbookEntry, entry_id)
    if not row:
        raise HTTPException(404, "Entry not found")
    row.hidden = not row.hidden
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{entry_id}")
def delete_entry(entry_id: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    row = db.get(GuestbookEntry, entry_id)
    if not row:
        raise HTTPException(404, "Entry not found")
    db.delete(row)
    db.commit()
    return {"ok": True}
