from typing import Literal

from pydantic import BaseModel, Field


Gender = Literal["男", "女", "保密"]


class MiniVisitRequest(BaseModel):
    client_id: str = Field(min_length=8, max_length=128)
    device_model: str | None = Field(default=None, max_length=120)
    gender: Gender | None = None
    age: int | None = Field(default=None, ge=1, le=120)
    region: str | None = Field(default=None, max_length=120)


class MiniProfileUpdate(BaseModel):
    client_id: str = Field(min_length=8, max_length=128)
    device_model: str | None = Field(default=None, max_length=120)
    gender: Gender | None = None
    age: int | None = Field(default=None, ge=1, le=120)
    region: str | None = Field(default=None, max_length=120)


class MiniProfileResponse(BaseModel):
    client_id: str
    gender: Gender | None = None
    age: int | None = None
    region: str | None = None
    device_model: str | None = None
    visit_count: int = 0
    print_count: int = 0
