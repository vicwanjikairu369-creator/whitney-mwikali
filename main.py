"""
Whitney Mwikali — Personal Website
FastAPI entry point. Vercel-compatible (no local filesystem writes).
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.database import Base, engine, SessionLocal
from app.models import Resume
from app.routers import (
    auth, moments, videos, music, resume, tasks, contacts,
    birthdays, weather, uploads, settings as settings_router, meta,
)


# ============================================================
# 1. Create tables (safe — will not crash boot on failure)
# ============================================================
try:
    Base.metadata.create_all(bind=engine)
    print("[DB] Tables ready")
except Exception as e:
    print(f"[DB] create_all failed: {e}")


# ============================================================
# 2. Seed résumé (safe)
# ============================================================
def _seed_resume() -> None:
    try:
        db = SessionLocal()
        if not db.query(Resume).first():
            db.add(Resume(
                summary=("I'm a software engineer who believes technology should feel warm. "
                         "I design and build products that are fast, accessible and genuinely "
                         "delightful — and I talk about the journey loudly enough that other "
                         "women feel invited into the room."),
                skills=["JavaScript", "TypeScript", "React", "Next.js", "Node.js",
                        "Python", "PostgreSQL", "REST & GraphQL", "Cloud (AWS/GCP)",
                        "UI Engineering", "Accessibility", "Product Thinking", "Public Speaking"],
                experience=[{
                    "role": "Senior Software Engineer",
                    "org": "Tech Company · Nairobi",
                    "period": "2023 — Present",
                    "points": ["Lead front-end architecture for a platform serving 200k+ monthly users.",
                               "Cut median page load by 46% through code-splitting and edge caching.",
                               "Mentor four junior engineers; run the internal accessibility guild."]
                }],
                education=[{
                    "role": "BSc. Computer Science",
                    "org": "University",
                    "period": "2017 — 2021",
                    "points": ["First Class Honours. President of the Women in Tech chapter."]
                }],
            ))
            db.commit()
            print("[SEED] Default résumé created")
        db.close()
    except Exception as e:
        print(f"[SEED] Skipped: {e}")


_seed_resume()


# ============================================================
# 3. App
# ============================================================
app = FastAPI(
    title=settings.app_name,
    description="Personal website & portfolio for Whitney Mwikali.",
    version="1.0.0",
)

_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 4. Routers
# ============================================================
for r in (auth.router, moments.router, videos.router, music.router,
          resume.router, tasks.router, contacts.router, birthdays.router,
          weather.router, uploads.router, settings_router.router, meta.router):
    app.include_router(r)


# ============================================================
# 5. Static frontend (safe on Vercel — read-only is fine here)
# ============================================================
BASE_DIR = Path(__file__).resolve().parent
FRONTEND = BASE_DIR / "static"
if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND)), name="static")


# ============================================================
# 6. Root endpoints
# ============================================================
@app.get("/", include_in_schema=False)
def index():
    idx = FRONTEND / "index.html"
    if idx.exists():
        return FileResponse(idx)
    return {"message": f"{settings.app_name} API is running", "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["meta"])
def health():
    return {
        "ok": True,
        "app": settings.app_name,
        "storage": "r2" if settings.r2_access_key_id else "not-configured",
        "database": settings.database_url.split("://")[0],
    }