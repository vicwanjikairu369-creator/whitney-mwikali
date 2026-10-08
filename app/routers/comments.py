from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Comment, Moment, User
from ..schemas import CommentIn, CommentOut

router = APIRouter(prefix="/api/comments", tags=["comments"])


def _output(row: Comment, user: User) -> dict:
    return {"id": row.id, "moment_id": row.moment_id, "user_id": row.user_id,
            "name": user.name, "body": row.body, "created_at": row.created_at}


@router.get("/moment/{moment_id}", response_model=list[CommentOut])
def list_comments(moment_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    rows = db.query(Comment, User).join(User, User.id == Comment.user_id).filter(
        Comment.moment_id == moment_id, Comment.hidden.is_(False)
    ).order_by(Comment.created_at.asc()).all()
    return [_output(row, user) for row, user in rows]


@router.post("", response_model=CommentOut)
def add_comment(payload: CommentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.get(Moment, payload.moment_id):
        raise HTTPException(404, "Moment not found")
    recent = db.query(Comment).filter(
        Comment.user_id == user.id, Comment.moment_id == payload.moment_id,
        Comment.created_at >= datetime.utcnow() - timedelta(seconds=30),
    ).first()
    if recent:
        raise HTTPException(429, "Please wait before commenting on this moment again.")
    row = Comment(moment_id=payload.moment_id, user_id=user.id, body=payload.body.strip())
    db.add(row)
    db.commit()
    db.refresh(row)
    return _output(row, user)


@router.delete("/{comment_id}")
def delete_comment(comment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.get(Comment, comment_id)
    if not row:
        raise HTTPException(404, "Comment not found")
    if row.user_id != user.id and user.role != "me":
        raise HTTPException(403, "You can only delete your own comment.")
    db.delete(row)
    db.commit()
    return {"ok": True}
