from pathlib import Path
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.permissions import require_crm_access
from app.modules.portfolio_cms.models import PortfolioContent

router = APIRouter(prefix="/portfolio", tags=["Portfolio CMS"])
MEDIA = Path(__file__).resolve().parents[3] / "static" / "uploads" / "portfolio"

class Item(BaseModel):
    title: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=5000)
    image: str = Field(default="", max_length=500)

class Profile(BaseModel):
    name: str = Field(default="Victor Kairu", max_length=200)
    role: str = Field(default="Marketing Agent", max_length=200)
    bio: str = Field(default="", max_length=10000)
    portrait: str = Field(default="", max_length=500)
    projects: list[Item] = Field(default_factory=list, max_length=100)
    gallery: list[Item] = Field(default_factory=list, max_length=100)

def record(db):
    return db.query(PortfolioContent).filter_by(slug="mr-kairu").first()

@router.get("/mr-kairu/public")
def public(db: Session = Depends(get_db)):
    item = record(db)
    return {"published": item.published if item else None}

@router.get("/mr-kairu/admin")
def admin(db: Session = Depends(get_db), user=Depends(require_crm_access)):
    item = record(db)
    return {"draft": item.draft if item else Profile().model_dump(), "published": item.published if item else None}

@router.put("/mr-kairu/draft")
def save(data: Profile, db: Session = Depends(get_db), user=Depends(require_crm_access)):
    for url in [data.portrait] + [x.image for x in data.projects + data.gallery]:
        if url and not (url.startswith("/static/uploads/portfolio/") and "/" not in url[len("/static/uploads/portfolio/"):] and ".." not in url):
            raise HTTPException(400, "Use the portfolio image uploader.")
    item = record(db)
    if item:
        item.draft = data.model_dump()
    else:
        db.add(PortfolioContent(slug="mr-kairu", draft=data.model_dump()))
    db.commit()
    return {"ok": True}

@router.post("/mr-kairu/publish")
def publish(db: Session = Depends(get_db), user=Depends(require_crm_access)):
    item = record(db)
    if not item:
        raise HTTPException(400, "Save a draft first.")
    item.published = dict(item.draft)
    db.commit()
    return {"ok": True}

@router.post("/mr-kairu/upload")
async def upload(request: Request, user=Depends(require_crm_access)):
    mime = request.headers.get("content-type", "").split(";")[0].lower()
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
    if mime not in ext:
        raise HTTPException(400, "Choose JPG, PNG or WebP.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(413, "Maximum image size is 10 MB.")
    valid = {"image/jpeg": data[:3] == bytes.fromhex("ffd8ff"),
             "image/png": data[:8] == bytes.fromhex("89504e470d0a1a0a"),
             "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP"}
    if not valid[mime]:
        raise HTTPException(400, "Invalid image signature.")
    MEDIA.mkdir(parents=True, exist_ok=True)
    name = uuid4().hex + ext[mime]
    (MEDIA / name).write_bytes(data)
    return {"url": "/static/uploads/portfolio/" + name}
