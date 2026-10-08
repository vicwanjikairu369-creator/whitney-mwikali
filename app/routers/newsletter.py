import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_owner
from ..mailer import send_owner_email
from ..models import Subscriber
from ..schemas import SubscriberIn, SubscriberOut

router = APIRouter(prefix="/api/newsletter", tags=["newsletter"])


@router.post("")
def subscribe(payload: SubscriberIn, db: Session = Depends(get_db)):
    email = str(payload.email).strip().lower()
    existing = db.query(Subscriber).filter(Subscriber.email == email).first()
    if existing:
        return {"ok": True, "already": True}
    if db.query(Subscriber).count() >= 10000:
        raise HTTPException(503, "Newsletter signups are temporarily unavailable.")
    db.add(Subscriber(email=email))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"ok": True, "already": True}
    send_owner_email(f"New subscriber: {email}", f"New subscriber: {email}")
    return {"ok": True, "already": False}


@router.get("/export.csv")
def export_subscribers(db: Session = Depends(get_db), _=Depends(require_owner)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["email", "subscribed_at"])
    for subscriber in db.query(Subscriber).order_by(Subscriber.subscribed_at.desc()).all():
        writer.writerow([subscriber.email, subscriber.subscribed_at.isoformat()])
    output.seek(0)
    return StreamingResponse(output, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=subscribers.csv"})


@router.get("", response_model=list[SubscriberOut])
def list_subscribers(db: Session = Depends(get_db), _=Depends(require_owner)):
    return db.query(Subscriber).order_by(Subscriber.subscribed_at.desc()).all()


@router.delete("/{subscriber_id}")
def delete_subscriber(subscriber_id: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    row = db.get(Subscriber, subscriber_id)
    if not row:
        raise HTTPException(404, "Subscriber not found")
    db.delete(row)
    db.commit()
    return {"ok": True}
