from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_admin_id: int
    actor_name_snapshot: str
    actor_email_snapshot: str
    action: str
    entity_type: str | None
    entity_id: int | None
    entity_label: str | None
    details_json: dict[str, Any] | None
    request_id: str | None
    created_at: datetime


class AuditLogListData(BaseModel):
    items: list[AuditLogRead]
    total: int
    page: int
    page_size: int


class AuditLogListResponse(BaseModel):
    data: AuditLogListData
    request_id: str


class AuditLogResponse(BaseModel):
    data: AuditLogRead
    request_id: str


class AuditClearRequest(BaseModel):
    confirmation: str = Field(min_length=1, max_length=32)


class AuditClearData(BaseModel):
    event: AuditLogRead


class AuditClearResponse(BaseModel):
    data: AuditClearData
    request_id: str
