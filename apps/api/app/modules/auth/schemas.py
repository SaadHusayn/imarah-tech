import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.common.enums import Role
from app.modules.orgs.schemas import OrgSummary
from app.modules.users.schemas import validate_password_strength


class SignupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str
    company_name: str = Field(min_length=1, max_length=200)

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return validate_password_strength(v)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return validate_password_strength(v)


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["light", "dark", "system"] = "system"


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    role: Role
    must_change_password: bool
    contractor_id: uuid.UUID | None
    preferences: Preferences
    organization: OrgSummary | None
    project_ids: list[uuid.UUID] = Field(
        default_factory=list,
        description="Projects this user can access (empty for org admins = all projects).",
    )


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: MeOut
