from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.permissions import get_current_user
from app.core.tenancy import get_active_organization_membership
from app.modules.organizations.models import (
    Department, OrganizationMembership,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/management", tags=["Organization management"])


def now():
    return datetime.now(timezone.utc)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def manager(db, user, org_id):
    org, membership = get_active_organization_membership(
        db, user.id, org_id
    )
    if membership.member_type not in {"owner", "administrator"}:
        raise HTTPException(403, "Organization management access required.")
    return org, membership


def audit(db, org_id, user_id, action, target):
    db.execute(text("""
        INSERT INTO organization_management_audit
        (organization_id, actor_id, action, target, created_at)
        VALUES (:org, :actor, :action, :target, :created)
    """), {
        "org": org_id, "actor": user_id, "action": action,
        "target": str(target), "created": now(),
    })


def department_in_org(db, org_id, department_id):
    if department_id is None:
        return None
    dept = db.scalar(select(Department).where(
        Department.id == department_id,
        Department.organization_id == org_id,
        Department.status == "active",
    ))
    if not dept:
        raise HTTPException(404, "Active department not found.")
    return dept


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=1, max_length=40)


class DepartmentUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    manager_user_id: int | None = None


class InviteCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    department_id: int | None = None


class MemberUpdate(BaseModel):
    department_id: int | None = None
    status: str = "active"


class AcceptInvite(BaseModel):
    token: str = Field(min_length=32, max_length=200)


@router.get("/organizations/{org_id}/departments")
def departments(org_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    rows = db.scalars(select(Department).where(
        Department.organization_id == org_id
    ).order_by(Department.name)).all()
    return [{
        "id": d.id, "name": d.name, "code": d.code,
        "status": d.status, "manager_user_id": d.manager_user_id,
    } for d in rows]


@router.post("/organizations/{org_id}/departments", status_code=201)
def create_department(org_id: int, payload: DepartmentCreate,
                      db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    name, code = payload.name.strip(), payload.code.strip().upper()
    if not name or not code:
        raise HTTPException(422, "Department name and code are required.")

    existing = db.scalar(select(Department.id).where(
        Department.organization_id == org_id,
        Department.code == code,
    ))
    if existing:
        raise HTTPException(409, "Department code already exists.")

    dept = Department(
        organization_id=org_id, name=name, code=code, status="active"
    )
    db.add(dept)
    db.flush()
    audit(db, org_id, user.id, "department.created", dept.id)
    db.commit()
    return {"id": dept.id, "name": dept.name, "code": dept.code}


@router.patch("/organizations/{org_id}/departments/{department_id}")
def update_department(org_id: int, department_id: int,
                      payload: DepartmentUpdate,
                      db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    dept = department_in_org(db, org_id, department_id)

    if not payload.name.strip():
        raise HTTPException(422, "Department name is required.")

    if payload.manager_user_id is not None:
        member = db.scalar(select(OrganizationMembership).where(
            OrganizationMembership.organization_id == org_id,
            OrganizationMembership.user_id == payload.manager_user_id,
            OrganizationMembership.status == "active",
        ))
        if not member:
            raise HTTPException(400, "Manager must be an active organization member.")

    dept.name = payload.name.strip()
    dept.manager_user_id = payload.manager_user_id
    audit(db, org_id, user.id, "department.updated", dept.id)
    db.commit()
    return {"id": dept.id, "updated": True}


@router.get("/organizations/{org_id}/members")
def members(org_id: int, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    rows = db.execute(
        select(OrganizationMembership, User)
        .join(User, User.id == OrganizationMembership.user_id)
        .where(OrganizationMembership.organization_id == org_id)
    ).all()
    return [{
        "id": m.id, "user_id": u.id, "name": u.full_name,
        "email": u.email, "member_type": m.member_type,
        "department_id": m.department_id, "status": m.status,
    } for m, u in rows]


@router.patch("/organizations/{org_id}/members/{member_id}")
def update_member(org_id: int, member_id: int, payload: MemberUpdate,
                  db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    _, actor = manager(db, user, org_id)
    member = db.scalar(select(OrganizationMembership).where(
        OrganizationMembership.id == member_id,
        OrganizationMembership.organization_id == org_id,
    ))
    if not member:
        raise HTTPException(404, "Member not found.")

    if member.member_type == "owner" or member.user_id == user.id:
        raise HTTPException(403, "Cannot modify the owner or your own membership.")

    if member.member_type == "administrator" and actor.member_type != "owner":
        raise HTTPException(403, "Only the owner may modify administrators.")

    if payload.status not in {"active", "suspended"}:
        raise HTTPException(422, "Invalid membership status.")

    department_in_org(db, org_id, payload.department_id)
    member.department_id = payload.department_id
    member.status = payload.status
    audit(db, org_id, user.id, "member.updated", member.id)
    db.commit()
    return {"updated": True}


@router.post("/organizations/{org_id}/invitations", status_code=201)
def invite_staff(org_id: int, payload: InviteCreate,
                 db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    department_in_org(db, org_id, payload.department_id)

    email = payload.email.strip().lower()
    if email.count("@") != 1 or not all(email.split("@")):
        raise HTTPException(422, "Valid email required.")

    token = secrets.token_urlsafe(32)
    created = now()
    result = db.execute(text("""
        INSERT INTO organization_staff_invitations
        (organization_id, email, member_type, department_id, token_hash,
         invited_by, expires_at, created_at)
        VALUES (:org, :email, 'staff', :dept, :hash, :actor, :expires, :created)
    """), {
        "org": org_id, "email": email, "dept": payload.department_id,
        "hash": digest(token), "actor": user.id,
        "expires": created + timedelta(days=3), "created": created,
    })
    invite_id = result.lastrowid
    audit(db, org_id, user.id, "invitation.created", invite_id)
    db.commit()

    return {
        "id": invite_id,
        "email": email,
        "token": token,
        "expires_in_hours": 72,
        "message": "Share this single-use token securely with the invited staff member.",
    }


@router.get("/organizations/{org_id}/invitations")
def list_invitations(org_id: int, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    return [dict(row) for row in db.execute(text("""
        SELECT id, email, member_type, department_id, expires_at,
               accepted_at, revoked_at, created_at
        FROM organization_staff_invitations
        WHERE organization_id = :org ORDER BY id DESC
    """), {"org": org_id}).mappings()]


@router.delete("/organizations/{org_id}/invitations/{invite_id}")
def revoke_invite(org_id: int, invite_id: int,
                  db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    result = db.execute(text("""
        UPDATE organization_staff_invitations SET revoked_at = :now
        WHERE id = :id AND organization_id = :org
        AND accepted_at IS NULL AND revoked_at IS NULL
    """), {"now": now(), "id": invite_id, "org": org_id})
    if result.rowcount != 1:
        raise HTTPException(404, "Pending invitation not found.")
    audit(db, org_id, user.id, "invitation.revoked", invite_id)
    db.commit()
    return {"revoked": True}


@router.post("/invitations/accept")
def accept_invite(payload: AcceptInvite,
                  db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    # Conditional update prevents reuse of the same invitation.
    invitation = db.execute(text("""
        SELECT * FROM organization_staff_invitations
        WHERE token_hash = :hash
    """), {"hash": digest(payload.token)}).mappings().first()

    if not invitation:
        raise HTTPException(404, "Invitation not found.")

    if invitation["email"].casefold() != user.email.strip().casefold():
        raise HTTPException(403, "Invitation belongs to another account.")

    org_id = invitation["organization_id"]

    from app.modules.organizations.models import Organization
    org = db.get(Organization, org_id)
    if not org or org.status != "active":
        raise HTTPException(403, "Organization is inactive.")

    department_in_org(db, org_id, invitation["department_id"])

    existing = db.scalar(select(OrganizationMembership).where(
        OrganizationMembership.organization_id == org_id,
        OrganizationMembership.user_id == user.id,
    ))
    if existing:
        raise HTTPException(409, "An organization membership already exists.")

    result = db.execute(text("""
        UPDATE organization_staff_invitations SET accepted_at = :now
        WHERE id = :id AND accepted_at IS NULL AND revoked_at IS NULL
        AND expires_at > :now
    """), {"now": now(), "id": invitation["id"]})

    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Invitation expired, revoked or already used.")

    db.add(OrganizationMembership(
        organization_id=org_id,
        user_id=user.id,
        member_type="staff",
        department_id=invitation["department_id"],
        status="active",
    ))
    audit(db, org_id, user.id, "invitation.accepted", invitation["id"])
    db.commit()
    return {"accepted": True, "organization_id": org_id}


@router.get("/organizations/{org_id}/audit")
def audit_log(org_id: int, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    manager(db, user, org_id)
    return [dict(row) for row in db.execute(text("""
        SELECT id, actor_id, action, target, created_at
        FROM organization_management_audit
        WHERE organization_id = :org ORDER BY id DESC LIMIT 100
    """), {"org": org_id}).mappings()]
