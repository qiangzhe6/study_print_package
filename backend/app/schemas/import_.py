from pydantic import BaseModel, Field


class ImportCreateRequest(BaseModel):
    subject: str = Field(pattern="^(math|chinese|english)$")
    content_type: str = Field(min_length=1, max_length=40)
    source_description: str = Field(min_length=1, max_length=2000)
    rights_basis: str = Field(min_length=1, max_length=2000)
    grade: int | None = Field(default=None, ge=1, le=6)


class ImportRecordUpdate(BaseModel):
    normalized_payload: dict


class StagingRecordResponse(BaseModel):
    row_no: int
    normalized_payload: dict
    validation_errors: list
    review_status: str = "pending"
