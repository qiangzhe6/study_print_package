from typing import Literal
from pydantic import BaseModel, Field, model_validator


class MathGenerateRequest(BaseModel):
    grade: int = Field(ge=1, le=6)
    operations: list[Literal["add", "subtract", "multiply", "divide"]]
    count: int = Field(default=20, ge=1, le=50)
    operand_digits: list[int] | None = None
    left_digits: int | None = None
    right_digits: int | None = None
    difficulty: Literal["basic", "intermediate", "advanced"] = "basic"
    carry_borrow: Literal["unlimited", "mixed", "no_carry", "with_carry", "no_borrow", "with_borrow"] = "mixed"
    add_carry: Literal["unlimited", "carry", "no_carry"] = "unlimited"
    subtract_borrow: Literal["unlimited", "borrow", "no_borrow"] = "unlimited"
    division_mode: Literal["integer_only", "remainder_allowed"] = "integer_only"
    layout: Literal["normal", "vertical"] = "normal"
    result_range: tuple[int, int] | None = None
    deduplicate: bool = True
    seed: int | None = None

    @model_validator(mode="after")
    def validate_options(self):
        if not self.operations:
            raise ValueError("至少选择一种运算类型")
        if len(set(self.operations)) != len(self.operations):
            raise ValueError("运算类型不能重复")
        if self.operand_digits:
            if any(d not in (1, 2, 3) for d in self.operand_digits):
                raise ValueError("数字位数仅支持 1、2、3 位")
        for label, value in (("第一个数", self.left_digits), ("第二个数", self.right_digits)):
            if value is not None and value not in (1, 2, 3):
                raise ValueError(f"{label}位数仅支持 1、2、3 位")
        if self.result_range:
            low, high = self.result_range
            if low < 0 or high < low:
                raise ValueError("结果范围必须为非负且最小值不大于最大值")
        return self


class MathQuestionResponse(BaseModel):
    number: int
    operation: str
    left: int
    right: int
    answer: int
    remainder: int = 0
    expression: str
    answer_text: str


class GenerationFailureResponse(BaseModel):
    code: str = "NO_VALID_QUESTIONS"
    message: str
