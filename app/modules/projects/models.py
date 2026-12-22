from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )

    project_code: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(180),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        default="",
        nullable=False,
    )

    client_id: Mapped[int] = mapped_column(
        ForeignKey("crm_clients.id", ondelete="RESTRICT"),
        nullable=False,
    )

    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("sales_opportunities.id", ondelete="SET NULL"),
        nullable=True,
    )

    quotation_revision_id: Mapped[int | None] = mapped_column(
        ForeignKey("sales_quotation_revisions.id", ondelete="RESTRICT"),
        nullable=True,
    )

    project_manager_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="draft",
        nullable=False,
    )

    start_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    target_end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    actual_end_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    budget_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("identity_users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    organization = relationship("Organization")
    client = relationship("Client")
    opportunity = relationship("SalesOpportunity")
    quotation_revision = relationship("QuotationRevision")

    project_manager = relationship(
        "User",
        foreign_keys=[project_manager_user_id],
    )

    created_by = relationship(
        "User",
        foreign_keys=[created_by_user_id],
    )

    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "project_code",
            name="uq_projects_organization_code",
        ),
        CheckConstraint(
            "length(trim(project_code)) > 0",
            name="ck_projects_code_not_empty",
        ),
        CheckConstraint(
            "length(trim(title)) > 0",
            name="ck_projects_title_not_empty",
        ),
        CheckConstraint(
            "length(currency) = 3",
            name="ck_projects_currency_length",
        ),
        CheckConstraint(
            "budget_amount IS NULL OR budget_amount >= 0",
            name="ck_projects_budget_nonnegative",
        ),
        CheckConstraint(
            "target_end_date IS NULL OR start_date IS NULL "
            "OR target_end_date >= start_date",
            name="ck_projects_target_date_order",
        ),
        CheckConstraint(
            "actual_end_date IS NULL OR start_date IS NULL "
            "OR actual_end_date >= start_date",
            name="ck_projects_actual_date_order",
        ),
        CheckConstraint(
            "status IN ('draft', 'planned', 'active', "
            "'on_hold', 'completed', 'cancelled')",
            name="ck_projects_valid_status",
        ),
        Index("ix_projects_organization", "organization_id"),
        Index("ix_projects_client", "client_id"),
        Index("ix_projects_opportunity", "opportunity_id"),
        Index("ix_projects_quotation_revision", "quotation_revision_id"),
        Index("ix_projects_manager", "project_manager_user_id"),
        Index("ix_projects_status", "status"),
        Index("ix_projects_created", "created_at"),
    )
