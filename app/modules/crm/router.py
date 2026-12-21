from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.permissions import require_crm_access
from app.db.session import get_db
from app.modules.crm.models import Lead
from app.modules.crm.schemas import LeadCreate, LeadRead, LeadUpdate
from app.modules.identity.models import User

router = APIRouter(
    prefix="/crm",
    tags=["CRM"],
    dependencies=[Depends(require_crm_access)],
)


@router.post("/leads", response_model=LeadRead, status_code=201)
def create_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
):
    if (
        payload.assigned_to_user_id is not None
        and db.get(User, payload.assigned_to_user_id) is None
    ):
        raise HTTPException(404, "Assigned user not found.")

    lead = Lead(**payload.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/leads")
def list_leads(
    search: str | None = None,
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Lead)

    if search:
        term = f"%{search}%"
        query = query.where(or_(
            Lead.first_name.ilike(term),
            Lead.last_name.ilike(term),
            Lead.email.ilike(term),
            Lead.company_name.ilike(term),
        ))

    if status:
        query = query.where(Lead.status == status)

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    )

    leads = db.scalars(
        query.order_by(Lead.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": [LeadRead.model_validate(lead) for lead in leads],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/leads/{lead_id}", response_model=LeadRead)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(404, "Lead not found.")
    return lead


@router.patch("/leads/{lead_id}", response_model=LeadRead)
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(404, "Lead not found.")

    changes = payload.model_dump(exclude_unset=True)

    for field in ("first_name", "last_name", "source", "status", "notes"):
        if field in changes and changes[field] is None:
            raise HTTPException(422, f"{field} cannot be null.")

    assigned = changes.get("assigned_to_user_id")
    if assigned is not None and db.get(User, assigned) is None:
        raise HTTPException(404, "Assigned user not found.")

    for field, value in changes.items():
        setattr(lead, field, value)

    db.commit()
    db.refresh(lead)
    return lead
