import secrets
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.permissions import get_current_user, require_crm_access
from app.db.session import get_db
from app.modules.crm.models import Client, Lead
from app.modules.identity.models import User
from app.modules.sales.models import (
    Quotation,
    QuotationItem,
    QuotationRevision,
    SalesOpportunity,
)
from app.modules.sales.quotation_schemas import (
    QuotationCreate,
    QuotationRead,
    QuotationRevisionCreate,
    QuotationRevisionRead,
)
from app.modules.services.models import Service


router = APIRouter(
    prefix="/sales/quotations",
    tags=["Sales Quotations"],
    dependencies=[Depends(require_crm_access)],
)

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def validate_customer(db: Session, lead_id: int | None, client_id: int | None):
    if (lead_id is None) == (client_id is None):
        raise HTTPException(
            status_code=422,
            detail="A quotation must belong to exactly one lead or client.",
        )

    if lead_id is not None and db.get(Lead, lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found.")

    if client_id is not None and db.get(Client, client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found.")


def build_revision(
    db: Session,
    quotation: Quotation,
    payload: QuotationCreate | QuotationRevisionCreate,
    user_id: int,
) -> QuotationRevision:
    previous_number = db.scalar(
        select(func.max(QuotationRevision.revision_number)).where(
            QuotationRevision.quotation_id == quotation.id
        )
    ) or 0

    revision = QuotationRevision(
        quotation_id=quotation.id,
        revision_number=previous_number + 1,
        status="draft",
        currency=payload.currency,
        issue_date=payload.issue_date,
        valid_until=payload.valid_until,
        terms_and_conditions=payload.terms_and_conditions,
        notes=payload.notes,
        created_by_user_id=user_id,
    )

    subtotal_total = Decimal("0.00")
    discount_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    grand_total = Decimal("0.00")

    for item_data in payload.items:
        service = None

        if item_data.service_id is not None:
            service = db.get(Service, item_data.service_id)

            if service is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Service {item_data.service_id} not found.",
                )

            if not service.is_active:
                raise HTTPException(
                    status_code=422,
                    detail=f"Service {item_data.service_id} is inactive.",
                )

            service_code = service.code
            service_name = service.name
            description = item_data.description or service.description
        else:
            service_code = item_data.service_code.strip()
            service_name = item_data.service_name.strip()
            description = item_data.description

        quantity = item_data.quantity
        unit_price = money(item_data.unit_price)
        discount_percent = item_data.discount_percent
        tax_percent = item_data.tax_percent

        line_subtotal = money(quantity * unit_price)
        line_discount = money(
            line_subtotal * discount_percent / Decimal("100")
        )
        taxable_amount = line_subtotal - line_discount
        line_tax = money(taxable_amount * tax_percent / Decimal("100"))
        line_total = money(taxable_amount + line_tax)

        revision.items.append(
            QuotationItem(
                service_id=service.id if service else None,
                service_code=service_code,
                service_name=service_name,
                description=description,
                quantity=quantity,
                unit_price=unit_price,
                discount_percent=discount_percent,
                tax_percent=tax_percent,
                line_subtotal=line_subtotal,
                line_discount=line_discount,
                line_tax=line_tax,
                line_total=line_total,
            )
        )

        subtotal_total += line_subtotal
        discount_total += line_discount
        tax_total += line_tax
        grand_total += line_total

    revision.subtotal = money(subtotal_total)
    revision.discount_total = money(discount_total)
    revision.tax_total = money(tax_total)
    revision.grand_total = money(grand_total)

    quotation.revisions.append(revision)
    return revision


def load_quotation(db: Session, quotation_id: int):
    statement = (
        select(Quotation)
        .where(Quotation.id == quotation_id)
        .options(
            selectinload(Quotation.revisions).selectinload(
                QuotationRevision.items
            )
        )
    )
    return db.scalar(statement)


@router.post("", response_model=QuotationRead, status_code=201)
def create_quotation(
    payload: QuotationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_customer(db, payload.lead_id, payload.client_id)

    if payload.opportunity_id is not None:
        opportunity = db.get(SalesOpportunity, payload.opportunity_id)

        if opportunity is None:
            raise HTTPException(
                status_code=404,
                detail="Sales opportunity not found.",
            )

        if (
            opportunity.lead_id != payload.lead_id
            or opportunity.client_id != payload.client_id
        ):
            raise HTTPException(
                status_code=422,
                detail="The opportunity must belong to the same customer.",
            )

    quote_number = (
        f"ZAP-Q-{datetime.now(timezone.utc):%Y%m%d}-"
        f"{secrets.token_hex(4).upper()}"
    )

    quotation = Quotation(
        quote_number=quote_number,
        opportunity_id=payload.opportunity_id,
        lead_id=payload.lead_id,
        client_id=payload.client_id,
        created_by_user_id=current_user.id,
    )

    db.add(quotation)
    db.flush()

    build_revision(db, quotation, payload, current_user.id)

    db.commit()

    result = load_quotation(db, quotation.id)
    return result


@router.get("", response_model=list[QuotationRead])
def list_quotations(
    lead_id: int | None = Query(default=None, gt=0),
    client_id: int | None = Query(default=None, gt=0),
    opportunity_id: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    statement = select(Quotation).options(
        selectinload(Quotation.revisions).selectinload(
            QuotationRevision.items
        )
    )

    if lead_id is not None:
        statement = statement.where(Quotation.lead_id == lead_id)

    if client_id is not None:
        statement = statement.where(Quotation.client_id == client_id)

    if opportunity_id is not None:
        statement = statement.where(
            Quotation.opportunity_id == opportunity_id
        )

    return db.scalars(
        statement.order_by(Quotation.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()


@router.get("/{quotation_id}", response_model=QuotationRead)
def get_quotation(
    quotation_id: int,
    db: Session = Depends(get_db),
):
    quotation = load_quotation(db, quotation_id)

    if quotation is None:
        raise HTTPException(status_code=404, detail="Quotation not found.")

    return quotation


@router.post(
    "/{quotation_id}/revisions",
    response_model=QuotationRevisionRead,
    status_code=201,
)
def create_quotation_revision(
    quotation_id: int,
    payload: QuotationRevisionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    quotation = db.get(Quotation, quotation_id)

    if quotation is None:
        raise HTTPException(status_code=404, detail="Quotation not found.")

    revision = build_revision(db, quotation, payload, current_user.id)

    db.commit()
    db.refresh(revision)

    return revision
