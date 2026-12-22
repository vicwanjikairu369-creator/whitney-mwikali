from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class Lead(Base):
    __tablename__ = "crm_leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
    )

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)

    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(180), nullable=True)

    source: Mapped[str] = mapped_column(
        String(50), default="website", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="new", nullable=False
    )

    assigned_to_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
    )

    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    organization = relationship("Organization", foreign_keys=[organization_id])
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    inquiries = relationship("Inquiry", back_populates="lead")
    interactions = relationship("Interaction", back_populates="lead")

    __table_args__ = (
        Index("ix_crm_leads_organization", "organization_id"),
        Index("ix_crm_leads_email", "email"),
        Index("ix_crm_leads_status", "status"),
        Index("ix_crm_leads_source", "source"),
        Index("ix_crm_leads_assigned", "assigned_to_user_id"),
        Index("ix_crm_leads_created", "created_at"),
    )


class Client(Base):
    __tablename__ = "crm_clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
    )

    client_code: Mapped[str | None] = mapped_column(
        String(40), unique=True, nullable=True
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )

    converted_from_lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_leads.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)

    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(180), nullable=True)

    billing_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    billing_phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    billing_address: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(
        String(30), default="active", nullable=False
    )

    account_manager_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
    )

    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    organization = relationship("Organization", foreign_keys=[organization_id])
    user = relationship("User", foreign_keys=[user_id])
    converted_from_lead = relationship(
        "Lead", foreign_keys=[converted_from_lead_id]
    )
    account_manager = relationship(
        "User", foreign_keys=[account_manager_user_id]
    )

    inquiries = relationship("Inquiry", back_populates="client")
    interactions = relationship("Interaction", back_populates="client")

    __table_args__ = (
        Index("ix_crm_clients_organization", "organization_id"),
        Index("ix_crm_clients_email", "email"),
        Index("ix_crm_clients_status", "status"),
        Index("ix_crm_clients_company", "company_name"),
        Index("ix_crm_clients_manager", "account_manager_user_id"),
    )


class Inquiry(Base):
    __tablename__ = "crm_inquiries"

    id: Mapped[int] = mapped_column(primary_key=True)

    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_clients.id", ondelete="SET NULL"),
        nullable=True,
    )

    service_name: Mapped[str | None] = mapped_column(
        String(180), nullable=True
    )
    subject: Mapped[str] = mapped_column(String(220), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(
        String(30), default="new", nullable=False
    )
    priority: Mapped[str] = mapped_column(
        String(20), default="normal", nullable=False
    )
    source: Mapped[str] = mapped_column(
        String(50), default="website", nullable=False
    )

    assigned_to_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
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
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    lead = relationship("Lead", back_populates="inquiries")
    client = relationship("Client", back_populates="inquiries")
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])

    interactions = relationship("Interaction", back_populates="inquiry")

    __table_args__ = (
        CheckConstraint(
            "lead_id IS NOT NULL OR client_id IS NOT NULL",
            name="ck_crm_inquiry_has_contact",
        ),
        Index("ix_crm_inquiries_lead", "lead_id"),
        Index("ix_crm_inquiries_client", "client_id"),
        Index("ix_crm_inquiries_status", "status"),
        Index("ix_crm_inquiries_priority", "priority"),
        Index("ix_crm_inquiries_assigned", "assigned_to_user_id"),
        Index("ix_crm_inquiries_created", "created_at"),
    )


class Interaction(Base):
    __tablename__ = "crm_interactions"

    id: Mapped[int] = mapped_column(primary_key=True)

    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_clients.id", ondelete="SET NULL"),
        nullable=True,
    )
    inquiry_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_inquiries.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
    )

    interaction_type: Mapped[str] = mapped_column(
        String(40), default="note", nullable=False
    )
    channel: Mapped[str] = mapped_column(
        String(40), default="internal", nullable=False
    )
    direction: Mapped[str] = mapped_column(
        String(20), default="internal", nullable=False
    )

    subject: Mapped[str | None] = mapped_column(String(220), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    lead = relationship("Lead", back_populates="interactions")
    client = relationship("Client", back_populates="interactions")
    inquiry = relationship("Inquiry", back_populates="interactions")
    created_by = relationship("User", foreign_keys=[created_by_user_id])

    __table_args__ = (
        CheckConstraint(
            "lead_id IS NOT NULL OR client_id IS NOT NULL OR inquiry_id IS NOT NULL",
            name="ck_crm_interaction_has_contact",
        ),
        Index("ix_crm_interactions_lead", "lead_id"),
        Index("ix_crm_interactions_client", "client_id"),
        Index("ix_crm_interactions_inquiry", "inquiry_id"),
        Index("ix_crm_interactions_occurred", "occurred_at"),
        Index("ix_crm_interactions_created_by", "created_by_user_id"),
    )
