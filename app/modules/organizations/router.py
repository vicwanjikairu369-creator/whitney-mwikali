import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.permissions import get_current_user
from app.modules.identity.models import User
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    Department,
)
from app.modules.organizations.schemas import (
    OrganizationCreate,
    OrganizationRead,
    OrganizationMemberAdd,
    OrganizationMemberRead,
    MembershipStatusUpdate,
)

router = APIRouter(prefix="/organizations", tags=["Organizations"])


def make_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:150] or "organization"


def require_manager(db: Session, user_id: int, organization_id: int):
    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.status == "active",
    ).first()

    if organization is None:
        raise HTTPException(404, "Organization not found.")

    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.organization_id == organization_id,
        OrganizationMembership.user_id == user_id,
        OrganizationMembership.status == "active",
    ).first()

    if membership is None:
        raise HTTPException(403, "Active organization membership required.")

    if membership.member_type not in {"owner", "administrator"}:
        raise HTTPException(403, "Organization administrator access required.")

    return organization, membership


@router.post("", response_model=OrganizationRead, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    base = make_slug(payload.name)
    slug = base
    suffix = 2

    while db.query(Organization.id).filter(Organization.slug == slug).first():
        slug = f"{base[:175]}-{suffix}"
        suffix += 1

    organization = Organization(
        name=payload.name.strip(),
        legal_name=payload.legal_name,
        slug=slug,
        status="active",
    )

    db.add(organization)
    db.flush()

    db.add(OrganizationMembership(
        organization_id=organization.id,
        user_id=user.id,
        member_type="owner",
        status="active",
    ))

    db.commit()
    db.refresh(organization)
    return organization


@router.get("", response_model=list[OrganizationRead])
def list_my_organizations(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        db.query(Organization)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .filter(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
            Organization.status == "active",
        )
        .order_by(Organization.name)
        .all()
    )


@router.get("/{organization_id}", response_model=OrganizationRead)
def get_organization(
    organization_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    organization = db.query(Organization).join(
        OrganizationMembership
    ).filter(
        Organization.id == organization_id,
        Organization.status == "active",
        OrganizationMembership.user_id == user.id,
        OrganizationMembership.status == "active",
    ).first()

    if organization is None:
        raise HTTPException(404, "Organization not found.")

    return organization


@router.get("/{organization_id}/members", response_model=list[OrganizationMemberRead])
def list_members(
    organization_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_manager(db, user.id, organization_id)

    rows = db.query(
        OrganizationMembership, User
    ).join(
        User, User.id == OrganizationMembership.user_id
    ).filter(
        OrganizationMembership.organization_id == organization_id
    ).order_by(User.full_name).all()

    return [
        OrganizationMemberRead(
            id=membership.id,
            user_id=member.id,
            full_name=member.full_name,
            email=member.email,
            member_type=membership.member_type,
            status=membership.status,
            department_id=membership.department_id,
        )
        for membership, member in rows
    ]


@router.post("/{organization_id}/members", response_model=OrganizationMemberRead, status_code=201)
def add_member(
    organization_id: int,
    payload: OrganizationMemberAdd,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_manager(db, user.id, organization_id)

    target = db.query(User).filter(
        User.email == payload.email.strip().lower()
    ).first()

    if (
        target is None
        or not target.is_active
        or target.account_status != "active"
        or not target.email_verified
    ):
        raise HTTPException(404, "Active, verified user not found.")

    if payload.member_type == "administrator":
        is_owner = db.query(OrganizationMembership).filter(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.member_type == "owner",
            OrganizationMembership.status == "active",
        ).first()

        if not is_owner:
            raise HTTPException(403, "Only an owner can appoint an administrator.")

    if payload.department_id is not None:
        department = db.query(Department).filter(
            Department.id == payload.department_id,
            Department.organization_id == organization_id,
            Department.status == "active",
        ).first()

        if department is None:
            raise HTTPException(400, "Department does not belong to this organization.")

    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.organization_id == organization_id,
        OrganizationMembership.user_id == target.id,
    ).first()

    if membership and membership.status == "active":
        raise HTTPException(409, "User is already an active member.")

    if membership:
        membership.status = "active"
        membership.member_type = payload.member_type
        membership.department_id = payload.department_id
    else:
        membership = OrganizationMembership(
            organization_id=organization_id,
            user_id=target.id,
            member_type=payload.member_type,
            status="active",
            department_id=payload.department_id,
        )
        db.add(membership)

    db.commit()
    db.refresh(membership)

    return OrganizationMemberRead(
        id=membership.id,
        user_id=target.id,
        full_name=target.full_name,
        email=target.email,
        member_type=membership.member_type,
        status=membership.status,
        department_id=membership.department_id,
    )


@router.patch(
    "/{organization_id}/members/{membership_id}",
    response_model=OrganizationMemberRead,
)
def update_member_status(
    organization_id: int,
    membership_id: int,
    payload: MembershipStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _, actor_membership = require_manager(db, user.id, organization_id)

    membership = db.query(OrganizationMembership).filter(
        OrganizationMembership.id == membership_id,
        OrganizationMembership.organization_id == organization_id,
    ).first()

    if membership is None:
        raise HTTPException(404, "Membership not found.")

    if membership.member_type == "owner" and actor_membership.member_type != "owner":
        raise HTTPException(403, "Only an owner can change another owner's membership.")

    if membership.member_type == "owner" and payload.status != "active":
        other_owners = db.query(OrganizationMembership).filter(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.member_type == "owner",
            OrganizationMembership.status == "active",
            OrganizationMembership.id != membership.id,
        ).count()

        if other_owners == 0:
            raise HTTPException(409, "The organization must retain an active owner.")

    membership.status = payload.status
    db.commit()
    db.refresh(membership)

    member = db.get(User, membership.user_id)

    return OrganizationMemberRead(
        id=membership.id,
        user_id=member.id,
        full_name=member.full_name,
        email=member.email,
        member_type=membership.member_type,
        status=membership.status,
        department_id=membership.department_id,
    )
