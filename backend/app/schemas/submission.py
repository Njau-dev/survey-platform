from pydantic import BaseModel


class SubmissionData(BaseModel):
    status: str = "submitted"


class SubmissionResponse(BaseModel):
    data: SubmissionData
    request_id: str
