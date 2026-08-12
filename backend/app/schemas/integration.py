from typing import Literal

from pydantic import BaseModel


class IntegrationHealthData(BaseModel):
    status: Literal["available"]


class IntegrationHealthResponse(BaseModel):
    data: IntegrationHealthData
    request_id: str
