import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_owner
from ..models import BlogPost, User
from ..schemas import BlogIn, BlogOut, BlogSummary, BlogUpdate

router = APIRouter(prefix="/api/blog", tags=["blog"])


def _slugify(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")[:200].strip("-")
    return slug or "post"


@router.get("/admin/all", response_model=list[BlogOut])
def all_posts(db: Session = Depends(get_db), _=Depends(require_owner)):
    return db.query(BlogPost).order_by(BlogPost.created_at.desc()).all()


@router.get("", response_model=list[BlogSummary])
def published_posts(db: Session = Depends(get_db)):
    return db.query(BlogPost).filter(BlogPost.published.is_(True)).order_by(BlogPost.created_at.desc()).all()


@router.get("/{slug}", response_model=BlogOut)
def get_post(slug: str, db: Session = Depends(get_db)):
    post = db.query(BlogPost).filter_by(slug=slug, published=True).first()
    if not post:
        raise HTTPException(404, "Post not found")
    return post


@router.post("", response_model=BlogOut)
def create_post(payload: BlogIn, db: Session = Depends(get_db), _=Depends(require_owner)):
    slug = _slugify(payload.title)
    if db.query(BlogPost).filter_by(slug=slug).first():
        raise HTTPException(409, "A post with this title already exists. Change the title to make a unique slug.")
    post = BlogPost(slug=slug, **payload.model_dump())
    db.add(post)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A post with this title already exists.") from exc
    db.refresh(post)
    return post


@router.put("/{post_id}", response_model=BlogOut)
def update_post(post_id: int, payload: BlogUpdate, db: Session = Depends(get_db), _=Depends(require_owner)):
    post = db.get(BlogPost, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    changes = payload.model_dump(exclude_unset=True)
    if "title" in changes:
        slug = _slugify(changes["title"])
        duplicate = db.query(BlogPost).filter(BlogPost.slug == slug, BlogPost.id != post.id).first()
        if duplicate:
            raise HTTPException(409, "A post with this title already exists.")
        post.slug = slug
    for key, value in changes.items():
        setattr(post, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(post)
    return post


@router.delete("/{post_id}")
def delete_post(post_id: int, db: Session = Depends(get_db), _=Depends(require_owner)):
    post = db.get(BlogPost, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    db.delete(post)
    db.commit()
    return {"ok": True}
