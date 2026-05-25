from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(None, description="Refresh token to revoke")


class RefreshRequest(BaseModel):
    refresh_token: str


class AssignRoleRequest(BaseModel):
    email: EmailStr
    role: str = Field(min_length=2, max_length=32)
