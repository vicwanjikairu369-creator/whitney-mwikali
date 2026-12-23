from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.db import models  # Register new models.
from app.modules.identity.router import router as identity_router
from app.modules.crm.router import router as crm_router
from app.modules.services.router import router as services_router
from app.modules.sales.router import router as sales_router
from app.modules.sales.quotations import router as quotations_router
from app.modules.projects.router import router as projects_router
from app.modules.organizations.router import router as organizations_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.workspaces.router import router as workspace_router

BASE_DIR = Path(__file__).resolve().parent
FRONTEND = BASE_DIR / "static"

app = FastAPI(
    title=settings.app_name,
    description="ZAPTRUV Automation Tech business platform.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(identity_router, prefix="/api/v1")
app.include_router(crm_router, prefix="/api/v1")
app.include_router(services_router, prefix="/api/v1")
app.include_router(sales_router, prefix="/api/v1")
app.include_router(quotations_router, prefix="/api/v1")
app.include_router(projects_router, prefix="/api/v1")
app.include_router(organizations_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")
app.include_router(workspace_router, prefix="/api/v1")


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(FRONTEND / "login.html")


@app.get("/portal", include_in_schema=False)
def customer_portal_page():
    return FileResponse(FRONTEND / "portal.html")


@app.get("/staff", include_in_schema=False)
def staff_portal_page():
    return FileResponse(FRONTEND / "staff.html")


@app.get("/dashboard", include_in_schema=False)
def dashboard_page():
    return FileResponse(FRONTEND / "dashboard.html")


@app.get("/health", tags=["System"])
def health():
    return {"ok": True, "app": settings.app_name}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")



@app.get("/register", include_in_schema=False)
def page_register():
    return FileResponse(FRONTEND / "register.html")


@app.get("/forgot-password", include_in_schema=False)
def page_forgot_password():
    return FileResponse(FRONTEND / "forgot-password.html")


@app.get("/reset-password", include_in_schema=False)
def page_reset_password():
    return FileResponse(FRONTEND / "reset-password.html")


@app.get("/verify-email", include_in_schema=False)
def page_verify_email():
    return FileResponse(FRONTEND / "verify-email.html")


@app.get("/onboarding", include_in_schema=False)
def page_onboarding():
    return FileResponse(FRONTEND / "onboarding.html")


@app.get("/privacy", include_in_schema=False)
def page_privacy():
    return FileResponse(FRONTEND / "privacy.html")


@app.get("/terms", include_in_schema=False)
def page_terms():
    return FileResponse(FRONTEND / "terms.html")


@app.get("/cookies", include_in_schema=False)
def page_cookies():
    return FileResponse(FRONTEND / "cookies.html")


@app.get("/about", include_in_schema=False)
def public_about_page():
    from pathlib import Path
    from fastapi.responses import FileResponse
    return FileResponse(
        Path(__file__).resolve().parent / "static" / "about.html"
    )

from app.modules.about_cms.router import router as about_router
app.include_router(about_router, prefix="/api/v1")

@app.get("/admin/about", include_in_schema=False)
def about_admin_page():
    return FileResponse(FRONTEND / "about-admin.html")


from app.modules.management.router import router as management_router
app.include_router(management_router, prefix="/api/v1")


# ZAPTRUV TEAM MANAGEMENT
from app.modules.team.router import router as team_router
app.include_router(team_router)

# Portfolio CMS integration
from app.modules.portfolio_cms.router import router as portfolio_router
app.include_router(portfolio_router, prefix="/api/v1")

@app.get("/admin/portfolio", include_in_schema=False)
def portfolio_admin_page():
    return FileResponse(FRONTEND / "portfolio-admin.html")

@app.get("/portfolio/mr-kairu", include_in_schema=False)
def portfolio_public_page():
    return FileResponse(FRONTEND / "portfolio-mr-kairu.html")

# Business operations
from app.modules.operations.router import router as operations_router
app.include_router(operations_router, prefix="/api/v1")

@app.get("/operations", include_in_schema=False)
def operations_page():
    return FileResponse(FRONTEND / "operations.html")
