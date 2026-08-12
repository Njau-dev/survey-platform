from pydantic import BaseModel, Field

from app.schemas.admin_user import AdminUserRead


class LoginRequest(BaseModel):
    email: str = Field(
        min_length=5,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(min_length=8, max_length=128)


class AuthResponse(BaseModel):
    user: AdminUserRead
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    message: str
