from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_owner
from ..models import BlogPost, Comment, Moment, Reaction, Subscriber, Video, Visit
from ..schemas import VisitIn

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.post("/visit")
def record_visit(payload: VisitIn, request: Request, db: Session = Depends(get_db)):
    path = payload.path.strip()[:200]
    if not path.startswith("/") or path.startswith("//") or path.startswith("/api/"):
        return {"ok": True, "ignored": True}
    row = Visit(path=path, referrer=payload.referrer.strip()[:500],
                user_agent=request.headers.get("user-agent", "")[:500])
    db.add(row)
    db.commit()
    return {"ok": True}


@router.get("/summary")
def summary(db: Session = Depends(get_db), _=Depends(require_owner)):
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = now - timedelta(days=7)
    top_referrers = db.query(Visit.referrer, func.count(Visit.id).label("count")).filter(
        Visit.referrer != ""
    ).group_by(Visit.referrer).order_by(func.count(Visit.id).desc()).limit(5).all()
    top_paths = db.query(Visit.path, func.count(Visit.id).label("count")).group_by(
        Visit.path
    ).order_by(func.count(Visit.id).desc()).limit(10).all()
    recent = db.query(Visit).order_by(Visit.created_at.desc()).limit(20).all()
    return {
        "total_moments": db.query(func.count(Moment.id)).scalar() or 0,
        "total_videos": db.query(func.count(Video.id)).scalar() or 0,
        "total_comments": db.query(func.count(Comment.id)).scalar() or 0,
        "total_reactions": db.query(func.count(Reaction.id)).scalar() or 0,
        "total_subscribers": db.query(func.count(Subscriber.id)).scalar() or 0,
        "total_posts": db.query(func.count(BlogPost.id)).scalar() or 0,
        "total_visits": db.query(func.count(Visit.id)).scalar() or 0,
        "today_visits": db.query(func.count(Visit.id)).filter(Visit.created_at >= today_start).scalar() or 0,
        "week_visits": db.query(func.count(Visit.id)).filter(Visit.created_at >= week_start).scalar() or 0,
        "top_referrers": [{"referrer": referrer, "count": count} for referrer, count in top_referrers],
        "top_paths": [{"path": path, "count": count} for path, count in top_paths],
        "recent": recent,
    }
