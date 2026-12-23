from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.tenancy import get_active_organization_membership
from app.modules.identity.models import User
from app.modules.organizations.models import (
    Department,
    OrganizationMembership,
)
from app.db.session import get_db

router = APIRouter(
    prefix="/api/v1/team",
    tags=["Organization Team"],
)


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=1, max_length=30)


class StaffCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    department_id: int | None = None


class DepartmentAssignment(BaseModel):
    department_id: int | None = None


def authorize(db, user, organization_id):
    organization, membership = (
        get_active_organization_membership(
            db,
            user.id,
            organization_id,
        )
    )

    if membership.member_type not in {
        "owner", "administrator", "admin"
    }:
        raise HTTPException(
            status_code=403,
            detail="Organization management access required.",
        )

    return organization


def check_department(db, organization_id, department_id):
    if department_id is None:
        return

    department = db.scalar(
        select(Department).where(
            Department.id == department_id,
            Department.organization_id == organization_id,
            Department.status == "active",
        )
    )

    if department is None:
        raise HTTPException(
            status_code=404,
            detail="Department not found in this organization.",
        )


@router.get("/organizations/{organization_id}")
def team_summary(
    organization_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    authorize(db, user, organization_id)

    departments = db.scalars(
        select(Department)
        .where(
            Department.organization_id == organization_id
        )
        .order_by(Department.name)
    ).all()

    members = db.execute(
        select(OrganizationMembership, User)
        .join(
            User,
            User.id == OrganizationMembership.user_id,
        )
        .where(
            OrganizationMembership.organization_id
            == organization_id
        )
    ).all()

    return {
        "departments": [
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "status": d.status,
            }
            for d in departments
        ],
        "members": [
            {
                "id": membership.id,
                "user_id": member.id,
                "name": member.full_name,
                "email": member.email,
                "member_type": membership.member_type,
                "department_id": membership.department_id,
                "status": membership.status,
            }
            for membership, member in members
        ],
    }


@router.post("/organizations/{organization_id}/departments")
def create_department(
    organization_id: int,
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    authorize(db, user, organization_id)

    name = payload.name.strip()
    code = payload.code.strip().upper()

    if not name or not code:
        raise HTTPException(400, "Name and code are required.")

    existing = db.scalar(
        select(Department).where(
            Department.organization_id == organization_id,
            func.lower(Department.code) == code.lower(),
        )
    )

    if existing:
        raise HTTPException(409, "Department code already exists.")

    department = Department(
        organization_id=organization_id,
        name=name,
        code=code,
        status="active",
    )

    db.add(department)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Department already exists.")

    db.refresh(department)

    return {
        "id": department.id,
        "name": department.name,
        "code": department.code,
    }


@router.post("/organizations/{organization_id}/members")
def add_staff(
    organization_id: int,
    payload: StaffCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    authorize(db, user, organization_id)

    check_department(
        db, organization_id, payload.department_id
    )

    email = payload.email.strip().lower()

    staff_user = db.scalar(
        select(User).where(func.lower(User.email) == email)
    )

    if (
        staff_user is None
        or not staff_user.is_active
        or not staff_user.email_verified
        or staff_user.account_status != "active"
    ):
        raise HTTPException(
            404,
            "No active, verified account found for this email.",
        )

    existing = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id
            == organization_id,
            OrganizationMembership.user_id == staff_user.id,
        )
    )

    if existing:
        raise HTTPException(
            409, "This account already belongs to the organization."
        )

    membership = OrganizationMembership(
        organization_id=organization_id,
        user_id=staff_user.id,
        department_id=payload.department_id,
        member_type="staff",
        status="active",
    )

    db.add(membership)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Membership already exists.")

    db.refresh(membership)

    return {
        "id": membership.id,
        "name": staff_user.full_name,
        "member_type": "staff",
        "status": "active",
    }


@router.patch(
    "/organizations/{organization_id}/members/{membership_id}"
)
def assign_department(
    organization_id: int,
    membership_id: int,
    payload: DepartmentAssignment,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    authorize(db, user, organization_id)

    check_department(
        db, organization_id, payload.department_id
    )

    membership = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.id == membership_id,
            OrganizationMembership.organization_id
            == organization_id,
        )
    )

    if membership is None:
        raise HTTPException(404, "Team member not found.")

    membership.department_id = payload.department_id
    db.commit()

    return {
        "id": membership.id,
        "department_id": membership.department_id,
    }
