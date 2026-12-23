"""Organisation-scoped dashboard summary API."""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.db.session import get_db
from app.modules.identity.models import User

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _table(db: Session, name: str):
    try:
        return Table(name, MetaData(), autoload_with=db.get_bind())
    except Exception:
        return None


def _plain(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _count(db, table, organization_id, extra=None):
    if table is None:
        return 0
    query = select(func.count()).select_from(table)
    if "organization_id" in table.c:
        query = query.where(table.c.organization_id == organization_id)
    if extra is not None:
        query = query.where(extra)
    return int(db.execute(query).scalar_one() or 0)


def _records(db, table, organization_id, limit=8):
    if table is None:
        return []

    query = select(table)
    if "organization_id" in table.c:
        query = query.where(table.c.organization_id == organization_id)

    if "created_at" in table.c:
        query = query.order_by(table.c.created_at.desc())
    elif "id" in table.c:
        query = query.order_by(table.c.id.desc())

    rows = db.execute(query.limit(limit)).mappings().all()
    return [
        {key: _plain(value) for key, value in row.items()}
        for row in rows
    ]


def _stage_counts(db, table, organization_id, field):
    if table is None or field not in table.c:
        return []

    query = select(
        table.c[field].label("label"),
        func.count().label("total"),
    )
    if "organization_id" in table.c:
        query = query.where(table.c.organization_id == organization_id)

    query = query.group_by(table.c[field]).order_by(func.count().desc())
    return [
        {"label": row.label or "Unspecified", "total": int(row.total)}
        for row in db.execute(query).all()
    ]


def _organization_memberships(db, user_id):
    memberships = _table(db, "organization_memberships")
    organizations = _table(db, "organizations")

    if memberships is None or organizations is None:
        return []

    query = (
        select(
            organizations.c.id,
            organizations.c.name,
            organizations.c.slug,
            organizations.c.status,
            memberships.c.member_type,
            memberships.c.department_id,
        )
        .select_from(
            memberships.join(
                organizations,
                memberships.c.organization_id == organizations.c.id,
            )
        )
        .where(
            memberships.c.user_id == user_id,
            memberships.c.status == "active",
            organizations.c.status == "active",
        )
        .order_by(organizations.c.name.asc())
    )

    return [
        {
            "id": row.id,
            "name": row.name,
            "slug": row.slug,
            "member_type": row.member_type,
            "department_id": row.department_id,
        }
        for row in db.execute(query).all()
    ]


def _monthly_activity(db, tables, organization_id):
    buckets = {}
    today = date.today()

    for offset in range(5, -1, -1):
        month_index = today.year * 12 + today.month - 1 - offset
        year, month_zero = divmod(month_index, 12)
        month = month_zero + 1
        key = f"{year:04d}-{month:02d}"
        buckets[key] = {"month": date(year, month, 1).strftime("%b"), "total": 0}

    for table in tables:
        if table is None or "created_at" not in table.c:
            continue

        query = select(table.c.created_at)
        if "organization_id" in table.c:
            query = query.where(table.c.organization_id == organization_id)

        for value, in db.execute(query).all():
            if not value:
                continue
            if isinstance(value, str):
                try:
                    value = datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError:
                    continue
            key = f"{value.year:04d}-{value.month:02d}"
            if key in buckets:
                buckets[key]["total"] += 1

    return list(buckets.values())


@router.get("/summary")
def dashboard_summary(
    organization_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    organizations = _organization_memberships(db, user.id)

    if not organizations:
        return {
            "user": {"id": user.id, "name": user.full_name, "email": user.email},
            "organizations": [],
            "organization": None,
            "metrics": {},
            "charts": {"leads": [], "opportunities": [], "projects": [], "activity": []},
            "recent": {"leads": [], "opportunities": [], "projects": [], "clients": []},
            "message": "Your account does not yet have an active organization membership.",
        }

    allowed_ids = {item["id"] for item in organizations}
    selected_id = organization_id if organization_id is not None else organizations[0]["id"]

    if selected_id not in allowed_ids:
        raise HTTPException(
            status_code=403,
            detail="You do not have access to this organization.",
        )

    organization = next(item for item in organizations if item["id"] == selected_id)

    # Only organization managers may read the administrative summary.
    # Membership is resolved server-side, never from a client-supplied role.
    if str(organization["member_type"]).strip().lower() not in {
        "owner", "administrator", "admin"
    }:
        raise HTTPException(
            status_code=403,
            detail="Administrative dashboard access denied.",
        )

    leads = _table(db, "crm_leads")
    clients = _table(db, "crm_clients")
    inquiries = _table(db, "crm_inquiries")
    opportunities = _table(db, "sales_opportunities")
    quotations = _table(db, "sales_quotations")
    revisions = _table(db, "sales_quotation_revisions")
    projects = _table(db, "projects")
    services = _table(db, "services_catalogue")

    lead_count = _count(db, leads, selected_id)
    client_count = _count(db, clients, selected_id)
    opportunity_count = _count(db, opportunities, selected_id)
    project_count = _count(db, projects, selected_id)
    quotation_count = _count(db, quotations, selected_id)
    service_count = _count(db, services, selected_id, services.c.is_active.is_(True) if services is not None and "is_active" in services.c else None)

    inquiry_count = 0
    if inquiries is not None:
        if leads is not None and clients is not None:
            from sqlalchemy import or_

            inquiry_query = (
                select(func.count())
                .select_from(inquiries)
                .outerjoin(leads, inquiries.c.lead_id == leads.c.id)
                .outerjoin(clients, inquiries.c.client_id == clients.c.id)
                .where(
                    or_(
                        leads.c.organization_id == selected_id,
                        clients.c.organization_id == selected_id,
                    )
                )
            )
            inquiry_count = int(db.execute(inquiry_query).scalar_one() or 0)

    pipeline_value = 0.0
    if opportunities is not None and "estimated_value" in opportunities.c:
        value_query = select(func.coalesce(func.sum(opportunities.c.estimated_value), 0))
        if "organization_id" in opportunities.c:
            value_query = value_query.where(opportunities.c.organization_id == selected_id)
        pipeline_value = float(db.execute(value_query).scalar_one() or 0)

    quoted_value = 0.0
    if quotations is not None and revisions is not None:
        quote_join = quotations.join(
            revisions,
            quotations.c.id == revisions.c.quotation_id,
        )
        quote_query = (
            select(func.coalesce(func.sum(revisions.c.grand_total), 0))
            .select_from(quote_join)
            .where(quotations.c.organization_id == selected_id)
        )
        if "status" in revisions.c:
            quote_query = quote_query.where(revisions.c.status != "draft")
        quoted_value = float(db.execute(quote_query).scalar_one() or 0)

    active_projects = 0
    if projects is not None and "status" in projects.c:
        active_projects = _count(
            db,
            projects,
            selected_id,
            projects.c.status.notin_(["completed", "cancelled", "archived"]),
        )

    return {
        "user": {"id": user.id, "name": user.full_name, "email": user.email},
        "organizations": organizations,
        "organization": organization,
        "metrics": {
            "leads": lead_count,
            "clients": client_count,
            "inquiries": inquiry_count,
            "opportunities": opportunity_count,
            "quotations": quotation_count,
            "projects": project_count,
            "active_projects": active_projects,
            "active_services": service_count,
            "pipeline_value": pipeline_value,
            "quoted_value": quoted_value,
            "currency": "KES",
        },
        "charts": {
            "leads": _stage_counts(db, leads, selected_id, "status"),
            "opportunities": _stage_counts(db, opportunities, selected_id, "stage"),
            "projects": _stage_counts(db, projects, selected_id, "status"),
            "activity": _monthly_activity(
                db,
                [leads, clients, opportunities, quotations, projects],
                selected_id,
            ),
        },
        "recent": {
            "leads": _records(db, leads, selected_id, 6),
            "opportunities": _records(db, opportunities, selected_id, 6),
            "projects": _records(db, projects, selected_id, 6),
            "clients": _records(db, clients, selected_id, 6),
        },
        "message": None,
    }
