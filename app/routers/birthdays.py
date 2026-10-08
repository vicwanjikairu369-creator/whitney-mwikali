from datetime import date, datetime
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Contact
from ..config import settings
from ..deps import get_current_user

router = APIRouter(prefix="/api/birthdays", tags=["birthdays"])

def _days_until(dob: str):
    if not dob: return None
    try:
        d = datetime.strptime(dob[:10], "%Y-%m-%d").date()
    except Exception:
        return None
    today = date.today()
    try:
        nxt = d.replace(year=today.year)
    except ValueError:
        nxt = d.replace(year=today.year, day=28)
    if nxt < today:
        try:
            nxt = d.replace(year=today.year + 1)
        except ValueError:
            nxt = d.replace(year=today.year + 1, day=28)
    return (nxt - today).days

@router.get("")
def board(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    people = [{
        "id": 0,
        "name": settings.owner_name,
        "dob": settings.owner_dob,
        "tag": "Whitney",
        "is_whitney": True,
    }]
    users = db.query(User).all() if user.role == "me" else [user]
    for u in users:
        people.append({"id": f"u{u.id}", "name": u.name, "dob": u.dob,
                       "tag": u.role, "is_whitney": False})
    q = db.query(Contact)
    if user.role != "me":
        q = q.filter(Contact.owner_id == user.id)
    for c in q.all():
        people.append({"id": f"c{c.id}", "name": c.name, "dob": c.dob,
                       "tag": "contact", "phone": c.phone, "is_whitney": False})

    for p in people:
        p["days"] = _days_until(p.get("dob", ""))
    people = [p for p in people if p["days"] is not None]
    people.sort(key=lambda p: p["days"])
    return people