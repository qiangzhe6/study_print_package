from typing import Literal

from pydantic import BaseModel, Field, model_validator


ChineseItemType = Literal["character", "word", "poem", "article", "dictation"]


class ChineseGenerateRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    item_type: ChineseItemType
    count: int = Field(default=20, ge=1, le=50)


class ChinesePrintRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    item_ids: list[int] = Field(min_length=1, max_length=50)
    include_answer_sheet: bool = True

    @model_validator(mode="after")
    def validate_unique_items(self):
        if len(set(self.item_ids)) != len(self.item_ids):
            raise ValueError("资料不能重复")
        return self
