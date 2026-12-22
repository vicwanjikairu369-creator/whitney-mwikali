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


# ============================================================
# CLIENT MANAGEMENT
# ============================================================

from app.modules.crm.models import Client, Inquiry, Interaction
from app.modules.crm.schemas import (
    ClientCreate, ClientRead, ClientUpdate,
    InquiryCreate, InquiryRead, InquiryUpdate,
    InteractionCreate, InteractionRead,
)
from app.core.permissions import get_current_user


@router.post("/clients", response_model=ClientRead, status_code=201)
def create_client(payload: ClientCreate, db: Session = Depends(get_db)):
    manager = payload.account_manager_user_id

    if manager is not None and db.get(User, manager) is None:
        raise HTTPException(404, "Account manager not found.")

    client = Client(**payload.model_dump())
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


@router.get("/clients")
def list_clients(
    search: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Client)

    if search:
        term = f"%{search}%"
        query = query.where(or_(
            Client.first_name.ilike(term),
            Client.last_name.ilike(term),
            Client.email.ilike(term),
            Client.company_name.ilike(term),
        ))

    if status:
        query = query.where(Client.status == status)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(Client.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": [ClientRead.model_validate(item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/clients/{client_id}", response_model=ClientRead)
def get_client(client_id: int, db: Session = Depends(get_db)):
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(404, "Client not found.")
    return client


@router.patch("/clients/{client_id}", response_model=ClientRead)
def update_client(
    client_id: int,
    payload: ClientUpdate,
    db: Session = Depends(get_db),
):
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(404, "Client not found.")

    changes = payload.model_dump(exclude_unset=True)

    for field in ("first_name", "last_name", "status", "notes"):
        if field in changes and changes[field] is None:
            raise HTTPException(422, f"{field} cannot be null.")

    manager = changes.get("account_manager_user_id")
    if manager is not None and db.get(User, manager) is None:
        raise HTTPException(404, "Account manager not found.")

    for field, value in changes.items():
        setattr(client, field, value)

    db.commit()
    db.refresh(client)
    return client


# ============================================================
# INQUIRY MANAGEMENT
# ============================================================

def validate_contact_links(db, lead_id=None, client_id=None, inquiry_id=None):
    for model, record_id, label in (
        (Lead, lead_id, "Lead"),
        (Client, client_id, "Client"),
        (Inquiry, inquiry_id, "Inquiry"),
    ):
        if record_id is not None and db.get(model, record_id) is None:
            raise HTTPException(404, f"{label} not found.")


@router.post("/inquiries", response_model=InquiryRead, status_code=201)
def create_inquiry(payload: InquiryCreate, db: Session = Depends(get_db)):
    validate_contact_links(db, payload.lead_id, payload.client_id)

    if (
        payload.assigned_to_user_id is not None
        and db.get(User, payload.assigned_to_user_id) is None
    ):
        raise HTTPException(404, "Assigned user not found.")

    inquiry = Inquiry(**payload.model_dump())
    db.add(inquiry)
    db.commit()
    db.refresh(inquiry)
    return inquiry


@router.get("/inquiries")
def list_inquiries(
    status: str | None = None,
    lead_id: int | None = None,
    client_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Inquiry)

    if status:
        query = query.where(Inquiry.status == status)
    if lead_id is not None:
        query = query.where(Inquiry.lead_id == lead_id)
    if client_id is not None:
        query = query.where(Inquiry.client_id == client_id)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(Inquiry.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": [InquiryRead.model_validate(item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/inquiries/{inquiry_id}", response_model=InquiryRead)
def get_inquiry(inquiry_id: int, db: Session = Depends(get_db)):
    inquiry = db.get(Inquiry, inquiry_id)
    if inquiry is None:
        raise HTTPException(404, "Inquiry not found.")
    return inquiry


@router.patch("/inquiries/{inquiry_id}", response_model=InquiryRead)
def update_inquiry(
    inquiry_id: int,
    payload: InquiryUpdate,
    db: Session = Depends(get_db),
):
    inquiry = db.get(Inquiry, inquiry_id)
    if inquiry is None:
        raise HTTPException(404, "Inquiry not found.")

    changes = payload.model_dump(exclude_unset=True)

    for field in ("subject", "message", "status", "priority", "source"):
        if field in changes and changes[field] is None:
            raise HTTPException(422, f"{field} cannot be null.")

    lead_id = changes.get("lead_id", inquiry.lead_id)
    client_id = changes.get("client_id", inquiry.client_id)

    if lead_id is None and client_id is None:
        raise HTTPException(422, "Inquiry requires a lead or client.")

    validate_contact_links(db, lead_id, client_id)

    assigned = changes.get("assigned_to_user_id")
    if assigned is not None and db.get(User, assigned) is None:
        raise HTTPException(404, "Assigned user not found.")

    for field, value in changes.items():
        setattr(inquiry, field, value)

    db.commit()
    db.refresh(inquiry)
    return inquiry


# ============================================================
# CUSTOMER INTERACTIONS
# ============================================================

@router.post("/interactions", response_model=InteractionRead, status_code=201)
def create_interaction(
    payload: InteractionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    validate_contact_links(
        db, payload.lead_id, payload.client_id, payload.inquiry_id
    )

    data = payload.model_dump(exclude_none=True)
    interaction = Interaction(**data, created_by_user_id=user.id)

    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction


@router.get("/interactions")
def list_interactions(
    lead_id: int | None = None,
    client_id: int | None = None,
    inquiry_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Interaction)

    if lead_id is not None:
        query = query.where(Interaction.lead_id == lead_id)
    if client_id is not None:
        query = query.where(Interaction.client_id == client_id)
    if inquiry_id is not None:
        query = query.where(Interaction.inquiry_id == inquiry_id)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.order_by(Interaction.occurred_at.desc(), Interaction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": [InteractionRead.model_validate(item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/interactions/{interaction_id}", response_model=InteractionRead)
def get_interaction(interaction_id: int, db: Session = Depends(get_db)):
    interaction = db.get(Interaction, interaction_id)
    if interaction is None:
        raise HTTPException(404, "Interaction not found.")
    return interaction


# ============================================================
# LEAD CONVERSION
# ============================================================

from sqlalchemy.exc import IntegrityError


@router.post("/leads/{lead_id}/convert", response_model=ClientRead, status_code=201)
def convert_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)

    if lead is None:
        raise HTTPException(404, "Lead not found.")

    existing = db.scalar(
        select(Client).where(Client.converted_from_lead_id == lead_id)
    )

    if existing is not None:
        raise HTTPException(409, "Lead has already been converted.")

    client = Client(
        first_name=lead.first_name,
        last_name=lead.last_name,
        email=lead.email,
        phone=lead.phone,
        company_name=lead.company_name,
        notes=lead.notes,
        account_manager_user_id=lead.assigned_to_user_id,
        converted_from_lead_id=lead.id,
        status="active",
    )

    try:
        db.add(client)
        db.flush()

        lead.status = "converted"

        inquiries = db.scalars(
            select(Inquiry).where(
                Inquiry.lead_id == lead_id,
                Inquiry.client_id.is_(None),
            )
        ).all()

        for inquiry in inquiries:
            inquiry.client_id = client.id

        interactions = db.scalars(
            select(Interaction).where(
                Interaction.lead_id == lead_id,
                Interaction.client_id.is_(None),
            )
        ).all()

        for interaction in interactions:
            interaction.client_id = client.id

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Lead conversion conflict.")

    db.refresh(client)
    return client
