from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

UserRole = Literal["user", "admin", "viewer"]


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    must_change_password: bool
    workspace_count: int = 0
    dataset_count: int = 0
    query_count: int = 0
    created_at: datetime


class AdminCreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(default="", max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = "user"
    must_change_password: bool = True


class AdminUpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    must_change_password: bool | None = None


class AdminResetPasswordRequest(BaseModel):
    mode: Literal["temp_password", "reset_token"] = "reset_token"
    temp_password: str | None = Field(default=None, min_length=8, max_length=128)


class PasswordResetRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    email: str
    full_name: str = ""
    note: str
    status: str
    expires_at: datetime | None
    handled_by: str | None
    created_at: datetime
    used_at: datetime | None


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str | None
    user_email: str | None = None
    event_type: str
    resource_type: str
    resource_id: str | None
    event_details_json: dict[str, Any]
    created_at: datetime


class AdminOverviewOut(BaseModel):
    total_users: int
    active_users: int
    suspended_users: int
    admin_users: int
    pending_reset_requests: int
    total_datasets: int
    total_queries: int
    blocked_queries: int
