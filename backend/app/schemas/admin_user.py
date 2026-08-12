from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AdminUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    is_active: bool
    is_superuser: bool
    last_login_at: datetime | None
    created_at: datetime


class AdminUserManagedRead(BaseModel):
    """Administrator record for administration screens; roles are intentionally absent."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class AdminUserDetail(AdminUserManagedRead):
    updated_at: datetime
    password_changed_at: datetime | None


class AdminUserCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=12, max_length=128)
    password_confirmation: str = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password_confirmation:
            raise ValueError("Password confirmation does not match.")
        return self


class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: str | None = Field(default=None, min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AdminPasswordChange(BaseModel):
    current_password: str | None = Field(default=None, min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
    new_password_confirmation: str = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.new_password_confirmation:
            raise ValueError("Password confirmation does not match.")
        return self


class AdminUserListData(BaseModel):
    items: list[AdminUserManagedRead]
    total: int
    page: int
    page_size: int


class AdminUserListResponse(BaseModel):
    data: AdminUserListData
    request_id: str


class AdminUserResponse(BaseModel):
    data: AdminUserDetail
    request_id: str


class AdminPasswordChangeData(BaseModel):
    user_id: int
    self_changed: bool


class AdminPasswordChangeResponse(BaseModel):
    data: AdminPasswordChangeData
    request_id: str
