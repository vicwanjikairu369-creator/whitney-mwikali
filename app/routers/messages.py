from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_owner
from ..mailer import send_owner_email
from ..models import ContactMessage
from ..schemas import ContactMessageIn, ContactMessageOut

router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.post("")
def create_message(payload: ContactMessageIn, db: Session = Depends(get_db)):
    if payload.website.strip():
        return {"ok": True}
    email = str(payload.email).strip().lower()
    recent = db.query(ContactMessage).filter(
        ContactMessage.email == email,
        ContactMessage.created_at >= datetime.utcnow() - timedelta(seconds=60),
    ).first()
    if recent:
        raise HTTPException(429, "Please wait a minute before sending another message.")
    row = ContactMessage(
        name=" ".join(payload.name.split()), email=email,
        subject=payload.subject.strip(), message=payload.message.strip(),
    )
    db.add(row)
    db.commit()
    send_owner_email(f"New contact form from {row.name}", row.message, reply_to=email)
    return {"ok": True}


@router.get("", response_model=list[ContactMessageOut])
def list_messages(db: Session = Depends(get_db), _=Depends(require_owner)):
    return db.query(ContactMessage).order_by(ContactMessage.created_at.desc()).all()


@router.patch("/{message_id}/read")
def mark_read(message_id: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    row = db.get(ContactMessage, message_id)
    if not row:
        raise HTTPException(404, "Message not found")
    row.is_read = True
    db.commit()
    return {"ok": True}


@router.delete("/{message_id}")
def delete_message(message_id: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    row = db.get(ContactMessage, message_id)
    if not row:
        raise HTTPException(404, "Message not found")
    db.delete(row)
    db.commit()
    return {"ok": True}
