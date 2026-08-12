from typing import Any

from pydantic import BaseModel


class AnalyticsResponse(BaseModel):
    data: dict[str, Any]
    request_id: str
