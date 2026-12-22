from datetime import date, datetime
from decimal import Decimal
from pydantic import Field, field_validator, model_validator

from app.modules.sales.schemas import SalesBase


class QuotationItemCreate(SalesBase):
    service_id: int | None = Field(default=None, gt=0)
    service_code: str = Field(default="", max_length=40)
    service_name: str = Field(default="", max_length=180)
    description: str = Field(default="", max_length=5000)

    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    discount_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    tax_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)

    @model_validator(mode="after")
    def require_service_details(self):
        if self.service_id is None and (
            not self.service_code.strip() or not self.service_name.strip()
        ):
            raise ValueError(
                "A custom item requires both a service code and service name."
            )
        return self


class QuotationCreate(SalesBase):
    opportunity_id: int | None = Field(default=None, gt=0)
    lead_id: int | None = Field(default=None, gt=0)
    client_id: int | None = Field(default=None, gt=0)

    currency: str = Field(min_length=3, max_length=3)
    issue_date: date | None = None
    valid_until: date | None = None
    terms_and_conditions: str = Field(default="", max_length=10000)
    notes: str = Field(default="", max_length=5000)
    items: list[QuotationItemCreate] = Field(min_length=1)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_customer_and_dates(self):
        if (self.lead_id is None) == (self.client_id is None):
            raise ValueError("Provide exactly one of lead_id or client_id.")

        if (
            self.issue_date is not None
            and self.valid_until is not None
            and self.valid_until < self.issue_date
        ):
            raise ValueError("valid_until cannot be earlier than issue_date.")

        return self


class QuotationRevisionCreate(SalesBase):
    currency: str = Field(min_length=3, max_length=3)
    issue_date: date | None = None
    valid_until: date | None = None
    terms_and_conditions: str = Field(default="", max_length=10000)
    notes: str = Field(default="", max_length=5000)
    items: list[QuotationItemCreate] = Field(min_length=1)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.issue_date is not None
            and self.valid_until is not None
            and self.valid_until < self.issue_date
        ):
            raise ValueError("valid_until cannot be earlier than issue_date.")
        return self


class QuotationItemRead(SalesBase):
    id: int
    service_id: int | None
    service_code: str
    service_name: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_percent: Decimal
    tax_percent: Decimal
    line_subtotal: Decimal
    line_discount: Decimal
    line_tax: Decimal
    line_total: Decimal


class QuotationRevisionRead(SalesBase):
    id: int
    quotation_id: int
    revision_number: int
    status: str
    currency: str
    issue_date: date | None
    valid_until: date | None
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    terms_and_conditions: str
    notes: str
    created_by_user_id: int
    created_at: datetime
    items: list[QuotationItemRead]


class QuotationRead(SalesBase):
    id: int
    quote_number: str
    opportunity_id: int | None
    lead_id: int | None
    client_id: int | None
    created_by_user_id: int
    created_at: datetime
    updated_at: datetime
    revisions: list[QuotationRevisionRead]
