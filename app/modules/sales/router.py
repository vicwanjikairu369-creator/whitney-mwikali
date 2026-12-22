from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_crm_access
from app.db.session import get_db
from app.modules.crm.models import Client, Lead
from app.modules.identity.models import User
from app.modules.sales.models import SalesOpportunity
from app.modules.sales.schemas import (
    OpportunityCreate,
    OpportunityRead,
    OpportunityUpdate,
)


router = APIRouter(
    prefix="/sales",
    tags=["Sales"],
    dependencies=[Depends(require_crm_access)],
)


def validate_opportunity_links(
    db: Session,
    lead_id: int | None,
    client_id: int | None,
    assigned_to_user_id: int | None,
):
    if lead_id is None and client_id is None:
        raise HTTPException(
            status_code=422,
            detail="An opportunity must belong to a lead or client.",
        )

    if lead_id is not None and db.get(Lead, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found.")

    if client_id is not None and db.get(Client, client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found.")

    if (
        assigned_to_user_id is not None
        and db.get(User, assigned_to_user_id) is None
    ):
        raise HTTPException(status_code=404, detail="Assigned user not found.")


@router.post(
    "/opportunities",
    response_model=OpportunityRead,
    status_code=201,
)
def create_opportunity(
    payload: OpportunityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_opportunity_links(
        db,
        payload.lead_id,
        payload.client_id,
        payload.assigned_to_user_id,
    )

    opportunity = SalesOpportunity(
        **payload.model_dump(),
        created_by_user_id=current_user.id,
    )

    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)

    return opportunity


@router.get("/opportunities")
def list_opportunities(
    search: str | None = Query(default=None, max_length=180),
    stage: str | None = Query(default=None, max_length=40),
    lead_id: int | None = Query(default=None, gt=0),
    client_id: int | None = Query(default=None, gt=0),
    assigned_to_user_id: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(SalesOpportunity)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                SalesOpportunity.title.ilike(term),
                SalesOpportunity.description.ilike(term),
            )
        )

    if stage:
        query = query.where(SalesOpportunity.stage == stage)

    if lead_id is not None:
        query = query.where(SalesOpportunity.lead_id == lead_id)

    if client_id is not None:
        query = query.where(SalesOpportunity.client_id == client_id)

    if assigned_to_user_id is not None:
        query = query.where(
            SalesOpportunity.assigned_to_user_id == assigned_to_user_id
        )

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    ) or 0

    items = db.scalars(
        query.order_by(SalesOpportunity.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": [
            OpportunityRead.model_validate(item)
            for item in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get(
    "/opportunities/{opportunity_id}",
    response_model=OpportunityRead,
)
def get_opportunity(
    opportunity_id: int,
    db: Session = Depends(get_db),
):
    opportunity = db.get(SalesOpportunity, opportunity_id)

    if opportunity is None:
        raise HTTPException(status_code=404, detail="Opportunity not found.")

    return opportunity


@router.patch(
    "/opportunities/{opportunity_id}",
    response_model=OpportunityRead,
)
def update_opportunity(
    opportunity_id: int,
    payload: OpportunityUpdate,
    db: Session = Depends(get_db),
):
    opportunity = db.get(SalesOpportunity, opportunity_id)

    if opportunity is None:
        raise HTTPException(status_code=404, detail="Opportunity not found.")

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=422,
            detail="At least one field must be supplied.",
        )

    for field in ("title", "description", "currency", "stage", "probability"):
        if field in changes and changes[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null.",
            )

    lead_id = changes.get("lead_id", opportunity.lead_id)
    client_id = changes.get("client_id", opportunity.client_id)
    assigned_to_user_id = changes.get(
        "assigned_to_user_id",
        opportunity.assigned_to_user_id,
    )

    validate_opportunity_links(
        db,
        lead_id,
        client_id,
        assigned_to_user_id,
    )

    for field, value in changes.items():
        setattr(opportunity, field, value)

    db.commit()
    db.refresh(opportunity)

    return opportunity
