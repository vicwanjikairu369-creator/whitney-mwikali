from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    legal_name: str | None = Field(default=None, max_length=220)


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    legal_name: str | None
    status: str
    created_at: datetime


class OrganizationMemberAdd(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    member_type: str = Field(default="staff", pattern="^(administrator|staff)$")
    department_id: int | None = None


class OrganizationMemberRead(BaseModel):
    id: int
    user_id: int
    full_name: str
    email: str
    member_type: str
    status: str
    department_id: int | None


class MembershipStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|suspended)$")
