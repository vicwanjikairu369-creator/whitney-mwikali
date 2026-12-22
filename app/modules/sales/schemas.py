from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


OpportunityStage = Literal[
    "qualification",
    "discovery",
    "proposal",
    "negotiation",
    "won",
    "lost",
]


class SalesBase(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
    )


class OpportunityCreate(SalesBase):
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=10000)

    lead_id: int | None = Field(default=None, gt=0)
    client_id: int | None = Field(default=None, gt=0)

    estimated_value: Decimal | None = Field(
        default=None,
        ge=0,
    )
    currency: str = Field(min_length=3, max_length=3)

    stage: OpportunityStage = "qualification"
    probability: int = Field(default=0, ge=0, le=100)
    expected_close_date: date | None = None
    assigned_to_user_id: int | None = Field(default=None, gt=0)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def require_contact(self):
        if self.lead_id is None and self.client_id is None:
            raise ValueError("An opportunity must belong to a lead or client.")
        return self


class OpportunityUpdate(SalesBase):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=10000)

    lead_id: int | None = Field(default=None, gt=0)
    client_id: int | None = Field(default=None, gt=0)

    estimated_value: Decimal | None = Field(
        default=None,
        ge=0,
    )
    currency: str | None = Field(default=None, min_length=3, max_length=3)

    stage: OpportunityStage | None = None
    probability: int | None = Field(default=None, ge=0, le=100)
    expected_close_date: date | None = None
    assigned_to_user_id: int | None = Field(default=None, gt=0)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def reject_empty_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be supplied.")
        return self


class OpportunityRead(SalesBase):
    id: int
    title: str
    description: str
    lead_id: int | None
    client_id: int | None
    estimated_value: Decimal | None
    currency: str
    stage: str
    probability: int
    expected_close_date: date | None
    assigned_to_user_id: int | None
    created_by_user_id: int
    created_at: datetime
    updated_at: datetime
