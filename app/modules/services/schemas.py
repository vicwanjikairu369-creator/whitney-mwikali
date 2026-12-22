from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ServiceBase(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True,
    )


class ServiceCreate(ServiceBase):
    code: str = Field(min_length=2, max_length=40)
    division: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=10000)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.upper().replace(" ", "-")

    @field_validator("division", "name")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value


class ServiceUpdate(ServiceBase):
    code: str | None = Field(default=None, min_length=2, max_length=40)
    division: str | None = Field(default=None, min_length=2, max_length=100)
    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=10000)
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return value.upper().replace(" ", "-")

    @field_validator("division", "name")
    @classmethod
    def reject_blank_text(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("This field cannot be blank.")
        return value

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class ServiceRead(ServiceBase):
    id: int
    code: str
    division: str
    name: str
    description: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
