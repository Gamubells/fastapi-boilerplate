from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.password_schemas import StrongPassword


class UserRole(StrEnum):
    USER = "user"
    MANAGER = "manager"
    ADMIN = "admin"


class UserBase(BaseModel):
    email: EmailStr


class UserCreate(UserBase):
    password: StrongPassword


class UserProfileUpdate(BaseModel):
    first_name: str | None = Field(None, max_length=80)
    last_name: str | None = Field(None, max_length=80)


class UserResponse(UserBase):
    id: int
    first_name: str | None = None
    last_name: str | None = None
    is_active: bool
    is_email_confirmed: bool
    roles: list[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
