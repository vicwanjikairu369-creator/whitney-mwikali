from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import require_crm_access
from app.db.session import get_db
from app.modules.services.models import Service
from app.modules.services.schemas import (
    ServiceCreate,
    ServiceRead,
    ServiceUpdate,
)

router = APIRouter(
    prefix="/services",
    tags=["Services Catalogue"],
    dependencies=[Depends(require_crm_access)],
)


@router.post("", response_model=ServiceRead, status_code=201)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Service).where(Service.code == payload.code)
    )

    if existing is not None:
        raise HTTPException(409, "A service with this code already exists.")

    service = Service(**payload.model_dump())
    db.add(service)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A service with this code already exists.")

    db.refresh(service)
    return service


@router.get("")
def list_services(
    search: str | None = Query(default=None, max_length=180),
    division: str | None = Query(default=None, max_length=100),
    is_active: bool | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(Service)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Service.code.ilike(term),
                Service.name.ilike(term),
                Service.description.ilike(term),
                Service.division.ilike(term),
            )
        )

    if division:
        query = query.where(Service.division.ilike(division.strip()))

    if is_active is not None:
        query = query.where(Service.is_active == is_active)

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    ) or 0

    items = db.scalars(
        query.order_by(Service.division, Service.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": [ServiceRead.model_validate(item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{service_id}", response_model=ServiceRead)
def get_service(
    service_id: int,
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)

    if service is None:
        raise HTTPException(404, "Service not found.")

    return service


@router.patch("/{service_id}", response_model=ServiceRead)
def update_service(
    service_id: int,
    payload: ServiceUpdate,
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)

    if service is None:
        raise HTTPException(404, "Service not found.")

    changes = payload.model_dump(exclude_unset=True)

    for field, value in changes.items():
        if value is None:
            raise HTTPException(422, f"{field} cannot be null.")

        setattr(service, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A service with this code already exists.")

    db.refresh(service)
    return service
