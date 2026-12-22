from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


ProjectStatus = Literal[
    "draft",
    "planned",
    "active",
    "on_hold",
    "completed",
    "cancelled",
]


class ProjectBase(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
    )

    project_code: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=20000)

    client_id: int = Field(gt=0)
    opportunity_id: int | None = Field(default=None, gt=0)
    quotation_revision_id: int | None = Field(default=None, gt=0)
    project_manager_user_id: int | None = Field(default=None, gt=0)

    status: ProjectStatus = "draft"

    start_date: date | None = None
    target_end_date: date | None = None
    actual_end_date: date | None = None

    budget_amount: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(min_length=3, max_length=3)

    @field_validator("project_code", "title")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("Currency must be a three-letter code.")
        return value

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.start_date
            and self.target_end_date
            and self.target_end_date < self.start_date
        ):
            raise ValueError("Target end date cannot precede start date.")

        if (
            self.start_date
            and self.actual_end_date
            and self.actual_end_date < self.start_date
        ):
            raise ValueError("Actual end date cannot precede start date.")

        return self


class ProjectCreate(ProjectBase):
    organization_id: int = Field(gt=0)


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
    )

    project_code: str | None = Field(default=None, min_length=1, max_length=40)
    title: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=20000)

    client_id: int | None = Field(default=None, gt=0)
    opportunity_id: int | None = Field(default=None, gt=0)
    quotation_revision_id: int | None = Field(default=None, gt=0)
    project_manager_user_id: int | None = Field(default=None, gt=0)

    status: ProjectStatus | None = None

    start_date: date | None = None
    target_end_date: date | None = None
    actual_end_date: date | None = None

    budget_amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)

    @field_validator("project_code", "title")
    @classmethod
    def reject_blank_values(cls, value):
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value):
        if value is None:
            return value
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("Currency must be a three-letter code.")
        return value


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    project_code: str
    title: str
    description: str

    client_id: int
    opportunity_id: int | None
    quotation_revision_id: int | None
    project_manager_user_id: int | None

    status: str
    start_date: date | None
    target_end_date: date | None
    actual_end_date: date | None

    budget_amount: Decimal | None
    currency: str

    created_by_user_id: int
    created_at: datetime
    updated_at: datetime


class ProjectList(BaseModel):
    items: list[ProjectRead]
    total: int
    page: int
    page_size: int
