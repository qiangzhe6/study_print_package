from typing import Literal

from pydantic import BaseModel, Field


class PrintQuestion(BaseModel):
    number: int
    operation: str
    left: int
    right: int
    answer: int
    remainder: int = 0


class PrintRequest(BaseModel):
    title: str = Field(default="小学口算练习", max_length=80)
    grade: str = Field(default="三年级", max_length=20)
    questions: list[PrintQuestion] = Field(min_length=1, max_length=50)
    include_name_date: bool = True
    include_answer_sheet: bool = True
    margin_mm: float = Field(default=12, ge=8, le=20)
    layout: Literal["normal", "vertical"] = "normal"


class PrintCreateResponse(BaseModel):
    id: str
    status: str = "completed"
    download_url: str
    expires_minutes: int
