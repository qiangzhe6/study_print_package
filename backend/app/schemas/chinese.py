from typing import Literal

from pydantic import BaseModel, Field, model_validator


ChineseItemType = Literal["character", "word", "poem", "article", "dictation"]
ChineseTemplateMode = Literal["tianzige", "pinyin_words", "poem_exam", "article_sheet", "standard"]


class ChineseGenerateRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    item_type: ChineseItemType
    count: int = Field(default=20, ge=1, le=50)
    semester: str | None = Field(default=None, max_length=20)
    unit_name: str | None = Field(default=None, max_length=120)
    character_category: Literal["category_1", "category_2"] | None = None


class ChinesePrintRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    item_ids: list[int] = Field(min_length=1, max_length=500)
    include_answer_sheet: bool = True
    template_mode: ChineseTemplateMode | None = None
    repetitions: int = Field(default=1, ge=1, le=10)

    @model_validator(mode="after")
    def validate_unique_items(self):
        if len(set(self.item_ids)) != len(self.item_ids):
            raise ValueError("资料不能重复")
        return self
