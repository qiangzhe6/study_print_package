import random
from dataclasses import dataclass
from typing import Literal

Operation = Literal["add", "subtract", "multiply", "divide"]
CarryMode = Literal["unlimited", "mixed", "no_carry", "with_carry", "no_borrow", "with_borrow"]
DivisionMode = Literal["integer_only", "remainder_allowed"]


GRADE_RULES = {
    1: {"digit_options": [1], "result_range": (0, 100)},
    2: {"digit_options": [1, 2], "result_range": (0, 999)},
    3: {"digit_options": [1, 2], "result_range": (0, 9999)},
    4: {"digit_options": [1, 2, 3], "result_range": (0, 99999)},
    5: {"digit_options": [2, 3], "result_range": (0, 999999)},
    6: {"digit_options": [2, 3], "result_range": (0, 9999999)},
}


@dataclass(frozen=True)
class MathConfig:
    grade: int
    operations: tuple[Operation, ...]
    count: int = 20
    operand_digits: tuple[int, ...] | None = None
    difficulty: Literal["basic", "intermediate", "advanced"] = "basic"
    carry_borrow: CarryMode = "mixed"
    division_mode: DivisionMode = "integer_only"
    result_range: tuple[int, int] | None = None
    deduplicate: bool = True
    seed: int | None = None


@dataclass(frozen=True)
class Question:
    number: int
    operation: Operation
    left: int
    right: int
    answer: int
    remainder: int = 0

    def expression(self) -> str:
        if self.operation == "add":
            return f"{self.left} + {self.right} = ___"
        if self.operation == "subtract":
            return f"{self.left} - {self.right} = ___"
        if self.operation == "multiply":
            return f"{self.left} × {self.right} = ___"
        if self.remainder:
            return f"{self.left} ÷ {self.right} = ___（余 ___）"
        return f"{self.left} ÷ {self.right} = ___"

    def answer_text(self) -> str:
        if self.operation == "divide" and self.remainder:
            quotient = self.answer
            return f"商 {quotient}，余数 {self.remainder}"
        return str(self.answer)


@dataclass(frozen=True)
class GenerationFailure:
    code: str
    message: str


def normalize_digits(config: MathConfig) -> tuple[int, ...]:
    return config.operand_digits or tuple(GRADE_RULES[config.grade]["digit_options"])


def has_carry(left: int, right: int) -> bool:
    carry = False
    while left or right:
        if (left % 10) + (right % 10) >= 10:
            carry = True
        left //= 10
        right //= 10
    return carry


def has_borrow(left: int, right: int) -> bool:
    borrow = False
    while left:
        if left % 10 < right % 10:
            borrow = True
        left //= 10
        right //= 10
    return borrow


def _digits_range(digits: int) -> tuple[int, int]:
    low = 1 if digits == 1 else 10 ** (digits - 1)
    high = (10 ** digits) - 1
    return low, high


def _result_range(config: MathConfig) -> tuple[int, int]:
    if config.result_range:
        return config.result_range
    return GRADE_RULES[config.grade]["result_range"]


def _matches_carry_mode(operation: str, left: int, right: int, mode: CarryMode) -> bool:
    if operation == "add":
        if mode in ("no_carry",):
            return not has_carry(left, right)
        if mode in ("with_carry",):
            return has_carry(left, right)
        return True
    if operation == "subtract":
        if mode in ("no_borrow",):
            return not has_borrow(left, right)
        if mode in ("with_borrow",):
            return has_borrow(left, right)
        return True
    return True


def generate_question(operation: Operation, rng: random.Random, digits_options: tuple[int, ...], config: MathConfig) -> Question | None:
    result_min, result_max = _result_range(config)
    left_digits = rng.choice(digits_options)
    right_digits = rng.choice(digits_options)
    left_min, left_max = _digits_range(left_digits)
    right_min, right_max = _digits_range(right_digits)

    if operation == "add":
        left = rng.randint(left_min, left_max)
        right = rng.randint(right_min, right_max)
        answer = left + right
        if result_min <= answer <= result_max and _matches_carry_mode(operation, left, right, config.carry_borrow):
            return Question(0, operation, left, right, answer)

    if operation == "subtract":
        left = rng.randint(left_min, left_max)
        right = rng.randint(right_min, right_max)
        if left < right:
            left, right = right, left
        answer = left - right
        if answer >= 0 and result_min <= answer <= result_max and _matches_carry_mode(operation, left, right, config.carry_borrow):
            return Question(0, operation, left, right, answer)

    if operation == "multiply":
        left = rng.randint(left_min, left_max)
        right = rng.randint(right_min, right_max)
        answer = left * right
        if result_min <= answer <= result_max:
            return Question(0, operation, left, right, answer)

    if operation == "divide":
        right = rng.randint(right_min, right_max)
        quotient = rng.randint(1, max(1, left_max))
        left = quotient * right
        remainder = 0
        if config.division_mode == "remainder_allowed":
            remainder = rng.randint(0, right - 1)
            left = quotient * right + remainder
        if right != 0 and result_min <= quotient <= result_max and left <= left_max:
            return Question(0, operation, left, right, quotient, remainder)
    return None


def generate_math(config: MathConfig) -> list[Question] | GenerationFailure:
    if config.grade not in GRADE_RULES:
        return GenerationFailure("NO_VALID_QUESTIONS", "年级必须为一至六年级，请选择有效年级。")
    if not config.operations:
        return GenerationFailure("NO_VALID_QUESTIONS", "至少选择一种运算类型。")
    if not 1 <= config.count <= 50:
        return GenerationFailure("NO_VALID_QUESTIONS", "题量必须在 1 至 50 道之间。")
    digits = normalize_digits(config)
    if any(d not in (1, 2, 3) for d in digits):
        return GenerationFailure("NO_VALID_QUESTIONS", "数字位数仅支持 1、2、3 位，请放宽位数限制。")

    rng = random.Random(config.seed)
    questions: list[Question] = []
    seen: set[tuple] = set()
    max_attempts = max(5000, config.count * 500)

    for _ in range(max_attempts):
        if len(questions) >= config.count:
            break
        operation = rng.choice(config.operations)
        question = generate_question(operation, rng, digits, config)
        if question is None:
            continue
        key = (question.operation, question.left, question.right)
        if config.deduplicate and key in seen:
            continue
        seen.add(key)
        questions.append(Question(len(questions) + 1, question.operation, question.left, question.right, question.answer, question.remainder))

    if len(questions) != config.count:
        return GenerationFailure(
            "NO_VALID_QUESTIONS",
            "当前规则组合无法生成足量题目，请放宽数字位数、进退位、结果范围或减少题量。",
        )

    # Validate answers from the same question object to prevent answer drift.
    for question in questions:
        if question.operation == "add" and question.answer != question.left + question.right:
            raise RuntimeError("生成题目的加法答案校验失败")
        if question.operation == "subtract" and question.answer != question.left - question.right:
            raise RuntimeError("生成题目的减法答案校验失败")
        if question.operation == "multiply" and question.answer != question.left * question.right:
            raise RuntimeError("生成题目的乘法答案校验失败")
        if question.operation == "divide":
            quotient, remainder = divmod(question.left, question.right)
            if question.answer != quotient or question.remainder != remainder:
                raise RuntimeError("生成题目的除法答案校验失败")
    return questions
