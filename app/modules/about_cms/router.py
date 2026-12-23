from pathlib import Path
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.permissions import require_crm_access
from app.modules.about_cms.models import AboutContent

router = APIRouter(prefix="/about-content", tags=["About CMS"])
MEDIA = Path(__file__).resolve().parents[3] / "static" / "uploads" / "about"

class Story(BaseModel):
    title: str = Field(max_length=200)
    body: str = Field(max_length=10000)
    media_url: str = Field(default="", max_length=500)
    media_type: Literal["image", "video"] = "image"

class AboutData(BaseModel):
    headline: str = Field(default="From Dream to Reality", max_length=200)
    introduction: str = Field(default="Discover. Build. Automate. Connect.", max_length=5000)
    mission: str = Field(default="", max_length=5000)
    vision: str = Field(default="", max_length=5000)
    background_video: str = Field(default="", max_length=500)
    background_image: str = Field(default="", max_length=500)
    creator_name: str = Field(default="", max_length=200)
    creator_bio: str = Field(default="", max_length=5000)
    creator_image: str = Field(default="", max_length=500)
    stories: list[Story] = Field(default_factory=list, max_length=100)

def initial():
    return AboutData(
        mission="To build practical digital solutions that automate workflows and connect people and businesses.",
        vision="To become a trusted technology ecosystem that turns ideas into meaningful solutions."
    ).model_dump()

def validate_media(data):
    urls = [data.background_video, data.background_image, data.creator_image]
    urls.extend(s.media_url for s in data.stories)
    for url in urls:
        if url and not url.startswith("/static/uploads/about/"):
            raise HTTPException(400, "Use media uploaded through the About manager.")

def record(db):
    return db.query(AboutContent).filter_by(slug="main").first()

@router.get("/public")
def public_content(db: Session = Depends(get_db)):
    item = record(db)
    return item.published if item and item.published else initial()

@router.get("/admin")
def admin_content(db: Session = Depends(get_db), user=Depends(require_crm_access)):
    item = record(db)
    return {"draft": item.draft if item else initial(),
            "published": item.published if item else None}

@router.put("/admin/draft")
def save_draft(data: AboutData, db: Session = Depends(get_db),
               user=Depends(require_crm_access)):
    validate_media(data)
    item = record(db)
    if not item:
        item = AboutContent(slug="main", draft=data.model_dump())
        db.add(item)
    else:
        item.draft = data.model_dump()
    db.commit()
    return {"ok": True}

@router.post("/admin/publish")
def publish(db: Session = Depends(get_db), user=Depends(require_crm_access)):
    item = record(db)
    if not item:
        raise HTTPException(400, "Save a draft first.")
    item.published = dict(item.draft)
    db.commit()
    return {"ok": True}

@router.post("/admin/upload")
async def upload(request: Request, user=Depends(require_crm_access)):
    mime = request.headers.get("content-type", "").split(";")[0].lower()
    extensions = {
        "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
        "video/mp4": ".mp4", "video/webm": ".webm",
    }
    if mime not in extensions:
        raise HTTPException(400, "Use JPG, PNG, WebP, MP4 or WebM.")
    limit = 30 * 1024 * 1024
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > limit:
            raise HTTPException(413, "Maximum upload size is 30 MB.")
    if not data:
        raise HTTPException(400, "Empty upload.")
    signatures = {
        "image/jpeg": bytes(data[:3]) == bytes.fromhex("ffd8ff"),
        "image/png": bytes(data[:8]) == bytes.fromhex("89504e470d0a1a0a"),
        "image/webp": bytes(data[:4]) == b"RIFF" and bytes(data[8:12]) == b"WEBP",
        "video/mp4": bytes(data[4:8]) == b"ftyp",
        "video/webm": bytes(data[:4]) == bytes.fromhex("1a45dfa3"),
    }
    if not signatures[mime]:
        raise HTTPException(400, "File signature does not match its type.")
    MEDIA.mkdir(parents=True, exist_ok=True)
    name = uuid4().hex + extensions[mime]
    (MEDIA / name).write_bytes(data)
    return {"url": "/static/uploads/about/" + name,
            "type": "video" if mime.startswith("video/") else "image"}
