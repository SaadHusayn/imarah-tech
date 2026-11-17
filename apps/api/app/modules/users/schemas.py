import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.common.enums import Role

# Roles an org admin can assign directly. Contractor logins are created from a
# contractor record (POST /contractors/{id}/login, Phase 1).
AssignableRole = Literal["org_admin", "site_manager", "viewer"]

_HAS_LETTER = re.compile(r"[A-Za-z]")
_HAS_DIGIT = re.compile(r"\d")


def validate_password_strength(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters")
    if len(v) > 128:
        raise ValueError("Password must be at most 128 characters")
    if not _HAS_LETTER.search(v) or not _HAS_DIGIT.search(v):
        raise ValueError("Password must contain at least one letter and one digit")
    return v


def normalise_phone(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    role: Role
    is_active: bool
    must_change_password: bool
    contractor_id: uuid.UUID | None
    last_login_at: datetime | None
    created_at: datetime


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(None, max_length=30)
    role: AssignableRole

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, v: str | None) -> str | None:
        return normalise_phone(v)


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(None, min_length=1, max_length=200)
    phone: str | None = Field(None, max_length=30)
    role: AssignableRole | None = None
    is_active: bool | None = None

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, v: str | None) -> str | None:
        return normalise_phone(v)


class UserWithTempPassword(BaseModel):
    user: UserOut
    temp_password: str = Field(description="Shown once. Share it with the user securely.")
