from typing import Literal

from pydantic import BaseModel, Field, model_validator


EnglishItemType = Literal["word", "phrase", "sentence"]
EnglishTemplateMode = Literal["four_line", "exam", "standard"]


class EnglishGenerateRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    item_type: EnglishItemType
    count: int = Field(default=20, ge=1, le=50)
    semester: str | None = Field(default=None, max_length=20)
    unit_name: str | None = Field(default=None, max_length=120)


class EnglishPrintRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    item_ids: list[int] = Field(min_length=1, max_length=500)
    include_answer_sheet: bool = True
    template_mode: EnglishTemplateMode | None = None
    repetitions: int = Field(default=1, ge=1, le=10)

    @model_validator(mode="after")
    def validate_unique_items(self):
        if len(set(self.item_ids)) != len(self.item_ids):
            raise ValueError("资料不能重复")
        return self
