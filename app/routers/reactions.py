from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Moment, Reaction, User
from ..schemas import ReactionIn, ReactionSummary

router = APIRouter(prefix="/api/reactions", tags=["reactions"])
ALLOWED_EMOJI = {"❤️", "🔥", "😍", "👏", "💜"}


@router.post("")
def toggle_reaction(payload: ReactionIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.emoji not in ALLOWED_EMOJI:
        raise HTTPException(400, "Choose one of the supported reactions.")
    if not db.get(Moment, payload.moment_id):
        raise HTTPException(404, "Moment not found")
    row = db.query(Reaction).filter_by(moment_id=payload.moment_id, user_id=user.id, emoji=payload.emoji).first()
    if row:
        db.delete(row)
        reacted = False
    else:
        db.add(Reaction(moment_id=payload.moment_id, user_id=user.id, emoji=payload.emoji))
        reacted = True
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"ok": True, "reacted": True}
    return {"ok": True, "reacted": reacted}


@router.get("/moment/{moment_id}", response_model=list[ReactionSummary])
def moment_reactions(moment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.get(Moment, moment_id):
        raise HTTPException(404, "Moment not found")
    rows = db.query(Reaction.emoji, func.count(Reaction.id)).filter(Reaction.moment_id == moment_id).group_by(Reaction.emoji).all()
    counts = dict(rows)
    mine = {r.emoji for r in db.query(Reaction).filter_by(moment_id=moment_id, user_id=user.id).all()}
    return [ReactionSummary(emoji=e, count=counts.get(e, 0), reacted=e in mine) for e in sorted(ALLOWED_EMOJI)]
