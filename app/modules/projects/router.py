from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.db.session import get_db
from app.modules.crm.models import Client
from app.modules.identity.models import User
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.projects.models import Project
from app.modules.projects.schemas import (
    ProjectCreate,
    ProjectList,
    ProjectRead,
    ProjectUpdate,
)
from app.modules.sales.models import (
    Quotation,
    QuotationRevision,
    SalesOpportunity,
)


router = APIRouter(
    prefix="/projects",
    tags=["Projects"],
)


def require_organization_membership(
    db: Session,
    organization_id: int,
    user: User,
) -> OrganizationMembership:
    organization = db.get(Organization, organization_id)

    if organization is None or organization.status != "active":
        raise HTTPException(
            status_code=404,
            detail="Active organization not found.",
        )

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
        )
    )

    if membership is None:
        raise HTTPException(
            status_code=403,
            detail="Active membership in this organization is required.",
        )

    return membership


def validate_project_links(
    db: Session,
    organization_id: int,
    client_id: int,
    opportunity_id: int | None,
    quotation_revision_id: int | None,
    project_manager_user_id: int | None,
):
    client = db.get(Client, client_id)

    if client is None:
        raise HTTPException(status_code=404, detail="Client not found.")

    if opportunity_id is not None:
        opportunity = db.get(SalesOpportunity, opportunity_id)

        if opportunity is None:
            raise HTTPException(
                status_code=404,
                detail="Sales opportunity not found.",
            )

        if opportunity.client_id != client_id:
            raise HTTPException(
                status_code=422,
                detail="The opportunity must belong to the selected client.",
            )

    quotation = None

    if quotation_revision_id is not None:
        result = db.execute(
            select(QuotationRevision, Quotation)
            .join(
                Quotation,
                Quotation.id == QuotationRevision.quotation_id,
            )
            .where(QuotationRevision.id == quotation_revision_id)
        ).first()

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Quotation revision not found.",
            )

        _, quotation = result

        if quotation.client_id != client_id:
            raise HTTPException(
                status_code=422,
                detail="The quotation must belong to the selected client.",
            )

        if (
            opportunity_id is not None
            and quotation.opportunity_id is not None
            and quotation.opportunity_id != opportunity_id
        ):
            raise HTTPException(
                status_code=422,
                detail="The quotation and project opportunity do not match.",
            )

    if project_manager_user_id is not None:
        manager = db.get(User, project_manager_user_id)

        if (
            manager is None
            or not manager.is_active
            or not manager.email_verified
            or manager.account_status != "active"
        ):
            raise HTTPException(
                status_code=422,
                detail="Project manager must be an active, verified user.",
            )

        manager_membership = db.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == project_manager_user_id,
                OrganizationMembership.status == "active",
            )
        )

        if manager_membership is None:
            raise HTTPException(
                status_code=422,
                detail="Project manager must be an active member of this organization.",
            )


def validate_project_dates(
    start_date: date | None,
    target_end_date: date | None,
    actual_end_date: date | None,
):
    if (
        start_date is not None
        and target_end_date is not None
        and target_end_date < start_date
    ):
        raise HTTPException(
            status_code=422,
            detail="Target end date cannot precede start date.",
        )

    if (
        start_date is not None
        and actual_end_date is not None
        and actual_end_date < start_date
    ):
        raise HTTPException(
            status_code=422,
            detail="Actual end date cannot precede start date.",
        )


@router.post(
    "",
    response_model=ProjectRead,
    status_code=201,
)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_organization_membership(
        db,
        payload.organization_id,
        current_user,
    )

    validate_project_links(
        db=db,
        organization_id=payload.organization_id,
        client_id=payload.client_id,
        opportunity_id=payload.opportunity_id,
        quotation_revision_id=payload.quotation_revision_id,
        project_manager_user_id=payload.project_manager_user_id,
    )

    project = Project(
        **payload.model_dump(),
        created_by_user_id=current_user.id,
    )

    db.add(project)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Project could not be created. Check the project code and supplied values.",
        )

    db.refresh(project)
    return project


@router.get(
    "",
    response_model=ProjectList,
)
def list_projects(
    organization_id: int = Query(gt=0),
    search: str | None = Query(default=None, max_length=180),
    status: str | None = Query(default=None, max_length=30),
    client_id: int | None = Query(default=None, gt=0),
    project_manager_user_id: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_organization_membership(
        db,
        organization_id,
        current_user,
    )

    query = select(Project).where(
        Project.organization_id == organization_id
    )

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Project.project_code.ilike(term),
                Project.title.ilike(term),
                Project.description.ilike(term),
            )
        )

    if status:
        query = query.where(Project.status == status)

    if client_id is not None:
        query = query.where(Project.client_id == client_id)

    if project_manager_user_id is not None:
        query = query.where(
            Project.project_manager_user_id == project_manager_user_id
        )

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    ) or 0

    projects = db.scalars(
        query.order_by(Project.created_at.desc(), Project.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ProjectList(
        items=projects,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{project_id}",
    response_model=ProjectRead,
)
def get_project(
    project_id: int,
    organization_id: int = Query(gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_organization_membership(
        db,
        organization_id,
        current_user,
    )

    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.organization_id == organization_id,
        )
    )

    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")

    return project


@router.patch(
    "/{project_id}",
    response_model=ProjectRead,
)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    organization_id: int = Query(gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_organization_membership(
        db,
        organization_id,
        current_user,
    )

    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.organization_id == organization_id,
        )
    )

    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=422,
            detail="Provide at least one field to update.",
        )

    required_fields = (
        "project_code",
        "title",
        "description",
        "client_id",
        "status",
        "currency",
    )

    for field in required_fields:
        if field in changes and changes[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null.",
            )

    resulting_client_id = changes.get("client_id", project.client_id)
    resulting_opportunity_id = changes.get(
        "opportunity_id",
        project.opportunity_id,
    )
    resulting_quotation_id = changes.get(
        "quotation_revision_id",
        project.quotation_revision_id,
    )
    resulting_manager_id = changes.get(
        "project_manager_user_id",
        project.project_manager_user_id,
    )

    resulting_start_date = changes.get("start_date", project.start_date)
    resulting_target_date = changes.get(
        "target_end_date",
        project.target_end_date,
    )
    resulting_actual_date = changes.get(
        "actual_end_date",
        project.actual_end_date,
    )

    validate_project_dates(
        resulting_start_date,
        resulting_target_date,
        resulting_actual_date,
    )

    validate_project_links(
        db=db,
        organization_id=organization_id,
        client_id=resulting_client_id,
        opportunity_id=resulting_opportunity_id,
        quotation_revision_id=resulting_quotation_id,
        project_manager_user_id=resulting_manager_id,
    )

    for field, value in changes.items():
        setattr(project, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Project update conflicts with an existing record or database constraint.",
        )

    db.refresh(project)
    return project
