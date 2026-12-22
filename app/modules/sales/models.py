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


class SalesOpportunity(Base):
    __tablename__ = "sales_opportunities"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_leads.id", ondelete="RESTRICT"),
        nullable=True,
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_clients.id", ondelete="RESTRICT"),
        nullable=True,
    )

    estimated_value: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    stage: Mapped[str] = mapped_column(
        String(40),
        default="qualification",
        nullable=False,
    )
    probability: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
    )
    expected_close_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    assigned_to_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("identity_users.id", ondelete="SET NULL"),
        nullable=True,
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

    organization = relationship("Organization", foreign_keys=[organization_id])
    lead = relationship("Lead")
    client = relationship("Client")
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    created_by = relationship("User", foreign_keys=[created_by_user_id])

    quotations = relationship(
        "Quotation",
        back_populates="opportunity",
    )

    __table_args__ = (
        CheckConstraint(
            "lead_id IS NOT NULL OR client_id IS NOT NULL",
            name="ck_sales_opportunity_has_contact",
        ),
        CheckConstraint(
            "probability >= 0 AND probability <= 100",
            name="ck_sales_opportunity_probability",
        ),
        CheckConstraint(
            "estimated_value IS NULL OR estimated_value >= 0",
            name="ck_sales_opportunity_estimated_value",
        ),
        Index("ix_sales_opportunities_organization", "organization_id"),
        Index("ix_sales_opportunities_stage", "stage"),
        Index("ix_sales_opportunities_lead", "lead_id"),
        Index("ix_sales_opportunities_client", "client_id"),
        Index("ix_sales_opportunities_assigned", "assigned_to_user_id"),
        Index("ix_sales_opportunities_created", "created_at"),
    )


class Quotation(Base):
    __tablename__ = "sales_quotations"

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=True,
    )

    quote_number: Mapped[str] = mapped_column(
        String(40),
        unique=True,
        nullable=False,
    )

    opportunity_id: Mapped[int | None] = mapped_column(
        ForeignKey("sales_opportunities.id", ondelete="SET NULL"),
        nullable=True,
    )
    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_leads.id", ondelete="RESTRICT"),
        nullable=True,
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("crm_clients.id", ondelete="RESTRICT"),
        nullable=True,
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

    organization = relationship("Organization", foreign_keys=[organization_id])
    opportunity = relationship(
        "SalesOpportunity",
        back_populates="quotations",
    )
    lead = relationship("Lead")
    client = relationship("Client")
    created_by = relationship("User", foreign_keys=[created_by_user_id])

    revisions = relationship(
        "QuotationRevision",
        back_populates="quotation",
        cascade="all, delete-orphan",
        order_by="QuotationRevision.revision_number",
    )

    __table_args__ = (
        CheckConstraint(
            "(lead_id IS NOT NULL AND client_id IS NULL) OR "
            "(lead_id IS NULL AND client_id IS NOT NULL)",
            name="ck_sales_quotation_exactly_one_customer",
        ),
        Index("ix_sales_quotations_organization", "organization_id"),
        Index("ix_sales_quotations_opportunity", "opportunity_id"),
        Index("ix_sales_quotations_lead", "lead_id"),
        Index("ix_sales_quotations_client", "client_id"),
        Index("ix_sales_quotations_created", "created_at"),
    )


class QuotationRevision(Base):
    __tablename__ = "sales_quotation_revisions"

    id: Mapped[int] = mapped_column(primary_key=True)

    quotation_id: Mapped[int] = mapped_column(
        ForeignKey("sales_quotations.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(nullable=False)

    status: Mapped[str] = mapped_column(
        String(30),
        default="draft",
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    discount_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    grand_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        nullable=False,
    )

    terms_and_conditions: Mapped[str] = mapped_column(
        Text,
        default="",
        nullable=False,
    )
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("identity_users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    quotation = relationship("Quotation", back_populates="revisions")
    created_by = relationship("User", foreign_keys=[created_by_user_id])

    items = relationship(
        "QuotationItem",
        back_populates="revision",
        cascade="all, delete-orphan",
        order_by="QuotationItem.id",
    )

    __table_args__ = (
        UniqueConstraint(
            "quotation_id",
            "revision_number",
            name="uq_sales_quotation_revision_number",
        ),
        CheckConstraint(
            "revision_number >= 1",
            name="ck_sales_quotation_revision_positive",
        ),
        CheckConstraint(
            "subtotal >= 0 AND discount_total >= 0 "
            "AND tax_total >= 0 AND grand_total >= 0",
            name="ck_sales_quotation_revision_totals_nonnegative",
        ),
        Index("ix_sales_quotation_revisions_status", "status"),
    )


class QuotationItem(Base):
    __tablename__ = "sales_quotation_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    revision_id: Mapped[int] = mapped_column(
        ForeignKey("sales_quotation_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    service_id: Mapped[int | None] = mapped_column(
        ForeignKey("services_catalogue.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Historical snapshots: catalogue edits must not rewrite old quotations.
    service_code: Mapped[str] = mapped_column(String(40), nullable=False)
    service_name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 3),
        nullable=False,
    )
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    tax_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=Decimal("0.00"),
        nullable=False,
    )

    line_subtotal: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )
    line_discount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    line_tax: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    line_total: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )

    revision = relationship("QuotationRevision", back_populates="items")
    service = relationship("Service")

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_sales_quotation_item_quantity_positive",
        ),
        CheckConstraint(
            "unit_price >= 0",
            name="ck_sales_quotation_item_price_nonnegative",
        ),
        CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name="ck_sales_quotation_item_discount_percent",
        ),
        CheckConstraint(
            "tax_percent >= 0 AND tax_percent <= 100",
            name="ck_sales_quotation_item_tax_percent",
        ),
        CheckConstraint(
            "line_subtotal >= 0 AND line_discount >= 0 "
            "AND line_tax >= 0 AND line_total >= 0",
            name="ck_sales_quotation_item_amounts_nonnegative",
        ),
        Index("ix_sales_quotation_items_revision", "revision_id"),
        Index("ix_sales_quotation_items_service", "service_id"),
    )
