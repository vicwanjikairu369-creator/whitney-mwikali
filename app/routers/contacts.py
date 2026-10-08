from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Contact, User
from ..schemas import ContactIn, ContactOut
from ..deps import get_current_user

router = APIRouter(prefix="/api/contacts", tags=["contacts"])

@router.get("", response_model=list[ContactOut])
def list_contacts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Contact)
    if user.role != "me":
        q = q.filter(Contact.owner_id == user.id)
    return q.order_by(Contact.name).all()

@router.post("", response_model=ContactOut)
def add_contact(payload: ContactIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    c = Contact(owner_id=user.id, **payload.model_dump())
    db.add(c); db.commit(); db.refresh(c)
    return c

@router.post("/bulk", response_model=list[ContactOut])
def add_contacts(payload: list[ContactIn], db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    created = []
    for p in payload:
        c = Contact(owner_id=user.id, **p.model_dump())
        db.add(c); created.append(c)
    db.commit()
    for c in created: db.refresh(c)
    return created

@router.delete("/{cid}")
def del_contact(cid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    c = db.get(Contact, cid)
    if not c: raise HTTPException(404, "Not found")
    if user.role != "me" and c.owner_id != user.id:
        raise HTTPException(403, "Forbidden")
    db.delete(c); db.commit()
    return {"ok": True}