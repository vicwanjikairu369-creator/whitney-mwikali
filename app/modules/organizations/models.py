
from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.identity.models import User


def utc_now():
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(180), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(180), unique=True, nullable=False
    )
    legal_name: Mapped[str | None] = mapped_column(
        String(220), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(30), default="active", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    departments = relationship(
        "Department",
        back_populates="organization",
        cascade="all, delete-orphan",
    )

    memberships = relationship(
        "OrganizationMembership",
        back_populates="organization",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_organizations_status", "status"),
    )


class Department(Base):
    __tablename__ = "organization_departments"

    id: Mapped[int] = mapped_column(primary_key=True)

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str | None] = mapped_column(
        String(40), nullable=True
    )

    manager_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30), default="active", nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    organization = relationship(
        "Organization",
        back_populates="departments",
    )

    manager: Mapped[User | None] = relationship(
        foreign_keys=[manager_user_id]
    )

    memberships = relationship(
        "OrganizationMembership",
        back_populates="department",
    )

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "name",
            name="uq_department_organization_name",
        ),
        UniqueConstraint(
            "organization_id",
            "code",
            name="uq_department_organization_code",
        ),
        Index("ix_departments_organization", "organization_id"),
    )


class OrganizationMembership(Base):
    __tablename__ = "organization_memberships"

    id: Mapped[int] = mapped_column(primary_key=True)

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("identity_users.id", ondelete="CASCADE"),
        nullable=False,
    )

    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("organization_departments.id", ondelete="SET NULL"),
        nullable=True,
    )

    member_type: Mapped[str] = mapped_column(
        String(30), default="staff", nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="active", nullable=False
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    organization = relationship(
        "Organization",
        back_populates="memberships",
    )

    user: Mapped[User] = relationship()

    department = relationship(
        "Department",
        back_populates="memberships",
    )

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "user_id",
            name="uq_organization_membership",
        ),
        Index("ix_memberships_user", "user_id"),
        Index("ix_memberships_organization", "organization_id"),
    )
