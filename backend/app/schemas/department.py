from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_id: int
    external_id: int
    name: str
    is_active: bool
    last_synced_at: datetime


class DepartmentListData(BaseModel):
    departments: list[DepartmentRead]
    refreshed: bool
    synchronized_at: datetime | None
    expires_at: datetime | None


class DepartmentListResponse(BaseModel):
    data: DepartmentListData
    request_id: str
