"""
Whitney Mwikali — Personal Website
FastAPI application entry point.

Features:
  - PostgreSQL (Neon) database
  - Cloudflare R2 file storage
  - JWT auth (email/password + Google)
  - Moments, videos, music, resume, tasks, birthdays, guestbook, blog, analytics
  - AI agent (Amani) powered by Gemini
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
    auth,
    moments,
    videos,
    music,
    resume,
    tasks,
    contacts,
    birthdays,
    weather,
    uploads,
    settings as settings_router,
    meta,
)

# ============================================================
# 1. Create database tables
# ============================================================
# NOTE: For production you should use Alembic migrations instead.
# This is fine for development and small sites.
Base.metadata.create_all(bind=engine)


# ============================================================
# 2. Seed default résumé (once, on first run)
# ============================================================
def _seed_resume() -> None:
    db = SessionLocal()
    try:
        if not db.query(Resume).first():
            db.add(
                Resume(
                    summary=(
                        "I'm a software engineer who believes technology should feel warm. "
                        "I design and build products that are fast, accessible and genuinely "
                        "delightful — and I talk about the journey loudly enough that other "
                        "women feel invited into the room."
                    ),
                    skills=[
                        "JavaScript", "TypeScript", "React", "Next.js",
                        "Node.js", "Python", "PostgreSQL", "REST & GraphQL",
                        "Cloud (AWS/GCP)", "UI Engineering", "Accessibility",
                        "Product Thinking", "Public Speaking",
                    ],
                    experience=[
                        {
                            "role": "Senior Software Engineer",
                            "org": "Tech Company · Nairobi",
                            "period": "2023 — Present",
                            "points": [
                                "Lead front-end architecture for a platform serving 200k+ monthly users.",
                                "Cut median page load by 46% through code-splitting and edge caching.",
                                "Mentor four junior engineers; run the internal accessibility guild.",
                            ],
                        },
                        {
                            "role": "Software Engineer",
                            "org": "Fintech Startup · Remote",
                            "period": "2021 — 2023",
                            "points": [
                                "Built and shipped the customer dashboard used by 40k businesses.",
                                "Introduced a design-token system adopted across five product teams.",
                            ],
                        },
                    ],
                    education=[
                        {
                            "role": "BSc. Computer Science",
                            "org": "University",
                            "period": "2017 — 2021",
                            "points": [
                                "First Class Honours. President of the Women in Tech chapter.",
                            ],
                        },
                    ],
                )
            )
            db.commit()
            print("[SEED] Default résumé created.")
    except Exception as e:
        print(f"[SEED] Skipped: {e}")
    finally:
        db.close()


_seed_resume()


# ============================================================
# 3. FastAPI app
# ============================================================
app = FastAPI(
    title=settings.app_name,
    description="Personal website & portfolio for Whitney Mwikali.",
    version="1.0.0",
)


# ============================================================
# 4. CORS
# ============================================================
_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# 5. Register all routers
# ============================================================
for r in (
    auth.router,
    moments.router,
    videos.router,
    music.router,
    resume.router,
    tasks.router,
    contacts.router,
    birthdays.router,
    weather.router,
    uploads.router,
    settings_router.router,
    meta.router,
):
    app.include_router(r)


# ============================================================
# 6. Static files & uploads fallback
# ============================================================
BASE_DIR = Path(__file__).resolve().parent

# -- Frontend (static/index.html)
FRONTEND = BASE_DIR / "static"
if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND)), name="static")

# -- Local uploads fallback (used only if R2 is not configured in .env)
UPLOADS = BASE_DIR / settings.upload_dir
UPLOADS.mkdir(exist_ok=True, parents=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS)), name="uploads")


# ============================================================
# 7. Root & health endpoints
# ============================================================
@app.get("/", include_in_schema=False)
def index():
    """Serve the SPA."""
    idx = FRONTEND / "index.html"
    if idx.exists():
        return FileResponse(idx)
    return {
        "message": f"{settings.app_name} API is running.",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["meta"])
def health():
    """Health check — useful for uptime monitors and Vercel."""
    return {
        "ok": True,
        "app": settings.app_name,
        "storage": "r2" if settings.r2_access_key_id else "local",
        "database": settings.database_url.split("://")[0],
    }


# ============================================================
# 8. Dev entrypoint
# ============================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)