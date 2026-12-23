from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.db.session import get_db
from app.modules.identity.models import User
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.crm.models import Client, Lead, Inquiry

router = APIRouter(prefix="/workspace", tags=["Workspaces"])


def _roles(user: User) -> set[str]:
    return {
        str(assignment.role.name).strip().lower()
        for assignment in user.roles
    }


def _memberships(db: Session, user: User):
    return db.execute(
        select(OrganizationMembership, Organization)
        .join(
            Organization,
            Organization.id == OrganizationMembership.organization_id,
        )
        .where(
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
            Organization.status == "active",
        )
    ).all()


@router.get("/destination")
def workspace_destination(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Resolve destinations from verified server-side relationships.
    Public registration never supplies or chooses a privileged role.
    """
    memberships = _memberships(db, user)
    active_memberships = [
        (membership, organization)
        for membership, organization in memberships
    ]

    privileged_types = {"owner", "administrator", "admin"}
    has_management_access = any(
        membership.member_type.strip().lower() in privileged_types
        for membership, _ in active_memberships
    )

    if active_memberships and has_management_access:
        destination = "/dashboard"
        workspace_type = "organization"
    elif active_memberships:
        destination = "/staff"
        workspace_type = "staff"
    else:
        client = db.scalar(
            select(Client).where(
                Client.user_id == user.id,
                Client.status == "active",
            )
        )
        if client is not None:
            destination = "/portal"
            workspace_type = "customer"
        else:
            destination = "/onboarding"
            workspace_type = "setup"

    return {
        "destination": destination,
        "workspace_type": workspace_type,
        "organizations": [
            {
                "id": organization.id,
                "name": organization.name,
                "member_type": membership.member_type,
            }
            for membership, organization in active_memberships
        ],
    }


@router.get("/customer/summary")
def customer_workspace_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    client = db.scalar(
        select(Client).where(
            Client.user_id == user.id,
            Client.status == "active",
        )
    )

    if client is None:
        raise HTTPException(
            status_code=403,
            detail="This account is not linked to an active customer profile. Contact your account manager.",
        )

    inquiries = db.scalars(
        select(Inquiry)
        .where(Inquiry.client_id == client.id)
        .order_by(Inquiry.created_at.desc(), Inquiry.id.desc())
        .limit(50)
    ).all()

    # Deliberately exclude internal notes, staff interactions,
    # billing details, assignments and other customers' records.
    return {
        "customer": {
            "name": f"{client.first_name} {client.last_name}".strip(),
            "company": client.company_name,
            "status": client.status,
        },
        "inquiries": [
            {
                "id": inquiry.id,
                "subject": inquiry.subject,
                "service": inquiry.service_name,
                "status": inquiry.status,
                "created_at": inquiry.created_at,
            }
            for inquiry in inquiries
        ],
    }


@router.get("/staff/summary")
def staff_workspace_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    memberships = _memberships(db, user)
    organization_ids = [
        organization.id for _, organization in memberships
    ]

    if not organization_ids:
        raise HTTPException(
            status_code=403,
            detail="You do not have an active staff organization membership.",
        )

    assigned_leads = db.scalars(
        select(Lead)
        .where(
            Lead.organization_id.in_(organization_ids),
            Lead.assigned_to_user_id == user.id,
        )
        .order_by(Lead.created_at.desc())
        .limit(50)
    ).all()

    assigned_inquiries = db.scalars(
        select(Inquiry)
        .outerjoin(Lead, Inquiry.lead_id == Lead.id)
        .outerjoin(Client, Inquiry.client_id == Client.id)
        .where(
            Inquiry.assigned_to_user_id == user.id,
            or_(
                Lead.organization_id.in_(organization_ids),
                Client.organization_id.in_(organization_ids),
            ),
        )
        .order_by(Inquiry.created_at.desc())
        .limit(50)
    ).all()

    return {
        "organizations": [
            {
                "id": organization.id,
                "name": organization.name,
                "department_id": membership.department_id,
            }
            for membership, organization in memberships
        ],
        "assigned_leads": [
            {
                "id": lead.id,
                "name": f"{lead.first_name} {lead.last_name}".strip(),
                "status": lead.status,
                "created_at": lead.created_at,
            }
            for lead in assigned_leads
        ],
        "assigned_inquiries": [
            {
                "id": inquiry.id,
                "subject": inquiry.subject,
                "status": inquiry.status,
                "created_at": inquiry.created_at,
            }
            for inquiry in assigned_inquiries
        ],
    }


@router.post("/organizations/{organization_id}/clients/{client_id}/link-account")
def link_customer_account(
    organization_id: int,
    client_id: int,
    db=Depends(get_db),
    user=Depends(get_current_user),
):
    """Allow an organization owner/admin to approve a verified customer link."""
    from sqlalchemy.exc import IntegrityError

    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Verify your email before managing customer account links.",
        )

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
        )
    )

    if membership is None:
        raise HTTPException(403, "Active organization membership required.")

    if str(membership.member_type or "").strip().lower() not in {
        "owner", "administrator", "admin"
    }:
        raise HTTPException(
            403,
            "Only organization owners and administrators can approve customer links.",
        )

    client = db.scalar(
        select(Client).where(
            Client.id == client_id,
            Client.organization_id == organization_id,
        )
    )

    if client is None:
        raise HTTPException(404, "Customer record not found in this organization.")

    if not client.email or client.email.strip().casefold() != (
        user.email or ""
    ).strip().casefold():
        raise HTTPException(
            409,
            "The verified account email does not match this customer record.",
        )

    if client.user_id is not None:
        if client.user_id == user.id:
            return {"linked": True, "message": "This account is already linked."}
        raise HTTPException(
            409,
            "This customer record is already linked to another account.",
        )

    already_linked = db.scalar(
        select(Client.id).where(Client.user_id == user.id)
    )
    if already_linked is not None:
        raise HTTPException(
            409,
            "This account is already linked to another customer record.",
        )

    client.user_id = user.id

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "The account link could not be completed because the account is already linked.",
        )

    return {
        "linked": True,
        "client_id": client.id,
        "organization_id": organization_id,
        "message": "Customer account linked successfully.",
    }


@router.delete("/organizations/{organization_id}/clients/{client_id}/link-account")
def unlink_customer_account(
    organization_id: int,
    client_id: int,
    db=Depends(get_db),
    user=Depends(get_current_user),
):
    """Allow an organization owner/admin to revoke a customer account link."""
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
        )
    )

    if membership is None:
        raise HTTPException(403, "Active organization membership required.")

    if str(membership.member_type or "").strip().lower() not in {
        "owner", "administrator", "admin"
    }:
        raise HTTPException(
            403,
            "Only organization owners and administrators can revoke customer links.",
        )

    client = db.scalar(
        select(Client).where(
            Client.id == client_id,
            Client.organization_id == organization_id,
        )
    )

    if client is None:
        raise HTTPException(404, "Customer record not found.")

    if client.user_id is None:
        return {"linked": False, "message": "This customer record is not linked."}

    client.user_id = None
    db.commit()

    return {
        "linked": False,
        "client_id": client.id,
        "organization_id": organization_id,
        "message": "Customer account access revoked.",
    }


@router.post("/organizations/{organization_id}/clients/{client_id}/link-account")
def link_customer_account(
    organization_id: int,
    client_id: int,
    db=Depends(get_db),
    user=Depends(get_current_user),
):
    """Allow an organization owner/admin to approve a verified customer link."""
    from sqlalchemy.exc import IntegrityError

    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Verify your email before managing customer account links.",
        )

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
        )
    )

    if membership is None:
        raise HTTPException(403, "Active organization membership required.")

    if str(membership.member_type or "").strip().lower() not in {
        "owner", "administrator", "admin"
    }:
        raise HTTPException(
            403,
            "Only organization owners and administrators can approve customer links.",
        )

    client = db.scalar(
        select(Client).where(
            Client.id == client_id,
            Client.organization_id == organization_id,
        )
    )

    if client is None:
        raise HTTPException(404, "Customer record not found in this organization.")

    if not client.email or client.email.strip().casefold() != (
        user.email or ""
    ).strip().casefold():
        raise HTTPException(
            409,
            "The verified account email does not match this customer record.",
        )

    if client.user_id is not None:
        if client.user_id == user.id:
            return {"linked": True, "message": "This account is already linked."}
        raise HTTPException(
            409,
            "This customer record is already linked to another account.",
        )

    already_linked = db.scalar(
        select(Client.id).where(Client.user_id == user.id)
    )
    if already_linked is not None:
        raise HTTPException(
            409,
            "This account is already linked to another customer record.",
        )

    client.user_id = user.id

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "The account link could not be completed because the account is already linked.",
        )

    return {
        "linked": True,
        "client_id": client.id,
        "organization_id": organization_id,
        "message": "Customer account linked successfully.",
    }


@router.delete("/organizations/{organization_id}/clients/{client_id}/link-account")
def unlink_customer_account(
    organization_id: int,
    client_id: int,
    db=Depends(get_db),
    user=Depends(get_current_user),
):
    """Allow an organization owner/admin to revoke a customer account link."""
    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
            OrganizationMembership.status == "active",
        )
    )

    if membership is None:
        raise HTTPException(403, "Active organization membership required.")

    if str(membership.member_type or "").strip().lower() not in {
        "owner", "administrator", "admin"
    }:
        raise HTTPException(
            403,
            "Only organization owners and administrators can revoke customer links.",
        )

    client = db.scalar(
        select(Client).where(
            Client.id == client_id,
            Client.organization_id == organization_id,
        )
    )

    if client is None:
        raise HTTPException(404, "Customer record not found.")

    if client.user_id is None:
        return {"linked": False, "message": "This customer record is not linked."}

    client.user_id = None
    db.commit()

    return {
        "linked": False,
        "client_id": client.id,
        "organization_id": organization_id,
        "message": "Customer account access revoked.",
    }
