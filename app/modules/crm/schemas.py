from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class CRMBase(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
    )


# LEADS

class LeadCreate(CRMBase):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(default="", max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=180)
    source: str = Field(default="website", max_length=50)
    status: str = Field(default="new", max_length=30)
    assigned_to_user_id: int | None = None
    notes: str = Field(default="", max_length=10000)


class LeadUpdate(CRMBase):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=180)
    source: str | None = Field(default=None, max_length=50)
    status: str | None = Field(default=None, max_length=30)
    assigned_to_user_id: int | None = None
    notes: str | None = Field(default=None, max_length=10000)


class LeadRead(CRMBase):
    id: int
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    company_name: str | None
    source: str
    status: str
    assigned_to_user_id: int | None
    notes: str
    created_at: datetime
    updated_at: datetime


# CLIENTS

class ClientCreate(CRMBase):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(default="", max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=180)
    billing_email: EmailStr | None = None
    billing_phone: str | None = Field(default=None, max_length=40)
    billing_address: str | None = Field(default=None, max_length=5000)
    status: str = Field(default="active", max_length=30)
    account_manager_user_id: int | None = None
    notes: str = Field(default="", max_length=10000)


class ClientUpdate(CRMBase):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=180)
    billing_email: EmailStr | None = None
    billing_phone: str | None = Field(default=None, max_length=40)
    billing_address: str | None = Field(default=None, max_length=5000)
    status: str | None = Field(default=None, max_length=30)
    account_manager_user_id: int | None = None
    notes: str | None = Field(default=None, max_length=10000)


class ClientRead(CRMBase):
    id: int
    client_code: str | None
    user_id: int | None
    converted_from_lead_id: int | None
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    company_name: str | None
    billing_email: str | None
    billing_phone: str | None
    billing_address: str | None
    status: str
    account_manager_user_id: int | None
    notes: str
    created_at: datetime
    updated_at: datetime


# INQUIRIES

class InquiryCreate(CRMBase):
    lead_id: int | None = None
    client_id: int | None = None
    service_name: str | None = Field(default=None, max_length=180)
    subject: str = Field(min_length=1, max_length=220)
    message: str = Field(min_length=1, max_length=20000)
    status: str = Field(default="new", max_length=30)
    priority: str = Field(default="normal", max_length=20)
    source: str = Field(default="website", max_length=50)
    assigned_to_user_id: int | None = None

    @model_validator(mode="after")
    def require_contact(self):
        if self.lead_id is None and self.client_id is None:
            raise ValueError("An inquiry must belong to a lead or client.")
        return self


class InquiryUpdate(CRMBase):
    lead_id: int | None = None
    client_id: int | None = None
    service_name: str | None = Field(default=None, max_length=180)
    subject: str | None = Field(default=None, min_length=1, max_length=220)
    message: str | None = Field(default=None, min_length=1, max_length=20000)
    status: str | None = Field(default=None, max_length=30)
    priority: str | None = Field(default=None, max_length=20)
    source: str | None = Field(default=None, max_length=50)
    assigned_to_user_id: int | None = None
    resolved_at: datetime | None = None


class InquiryRead(CRMBase):
    id: int
    lead_id: int | None
    client_id: int | None
    service_name: str | None
    subject: str
    message: str
    status: str
    priority: str
    source: str
    assigned_to_user_id: int | None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


# INTERACTIONS

class InteractionCreate(CRMBase):
    lead_id: int | None = None
    client_id: int | None = None
    inquiry_id: int | None = None
    interaction_type: str = Field(default="note", max_length=40)
    channel: str = Field(default="internal", max_length=40)
    direction: str = Field(default="internal", max_length=20)
    subject: str | None = Field(default=None, max_length=220)
    body: str = Field(min_length=1, max_length=20000)
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def require_contact(self):
        if all(
            value is None
            for value in (self.lead_id, self.client_id, self.inquiry_id)
        ):
            raise ValueError("An interaction must have a linked contact.")
        return self


class InteractionRead(CRMBase):
    id: int
    lead_id: int | None
    client_id: int | None
    inquiry_id: int | None
    created_by_user_id: int | None
    interaction_type: str
    channel: str
    direction: str
    subject: str | None
    body: str
    occurred_at: datetime
    created_at: datetime
