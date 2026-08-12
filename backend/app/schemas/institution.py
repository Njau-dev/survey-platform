from datetime import datetime

from pydantic import BaseModel, ConfigDict


class InstitutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    domain: str
    is_active: bool
    last_seen_at: datetime
    last_synced_at: datetime
    departments_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime


class InstitutionListResponse(BaseModel):
    data: list[InstitutionRead]
    request_id: str


class InstitutionDetailResponse(BaseModel):
    data: InstitutionRead
    request_id: str


class InstitutionSyncData(BaseModel):
    created: int
    updated: int
    activated: int
    deactivated: int
    synchronized_at: datetime


class InstitutionSyncResponse(BaseModel):
    data: InstitutionSyncData
    request_id: str
