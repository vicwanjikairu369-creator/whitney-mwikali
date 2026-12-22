"""Shared organization membership and access validation."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
)


def get_active_organization_membership(
    db: Session,
    user_id: int,
    organization_id: int,
) -> tuple[Organization, OrganizationMembership]:
    organization = (
        db.query(Organization)
        .filter(Organization.id == organization_id)
        .first()
    )

    if organization is None or organization.status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found.",
        )

    membership = (
        db.query(OrganizationMembership)
        .filter(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.status == "active",
        )
        .first()
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have active access to this organization.",
        )

    return organization, membership


def require_organization_membership(
    db: Session,
    user_id: int,
    organization_id: int,
) -> Organization:
    organization, _ = get_active_organization_membership(
        db,
        user_id,
        organization_id,
    )
    return organization
