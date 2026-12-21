import random
from dataclasses import dataclass, replace
from typing import Literal

Operation = Literal["add", "subtract", "multiply", "divide"]
CarryMode = Literal["unlimited", "mixed", "no_carry", "with_carry", "no_borrow", "with_borrow"]
AddCarryMode = Literal["unlimited", "carry", "no_carry"]
SubBorrowMode = Literal["unlimited", "borrow", "no_borrow"]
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
    add_carry: AddCarryMode = "unlimited"
    subtract_borrow: SubBorrowMode = "unlimited"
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


def _add_carry_mode(config: MathConfig) -> AddCarryMode:
    if config.add_carry != "unlimited":
        return config.add_carry
    if config.carry_borrow == "no_carry":
        return "no_carry"
    if config.carry_borrow == "with_carry":
        return "carry"
    return "unlimited"


def _sub_borrow_mode(config: MathConfig) -> SubBorrowMode:
    if config.subtract_borrow != "unlimited":
        return config.subtract_borrow
    if config.carry_borrow == "no_borrow":
        return "no_borrow"
    if config.carry_borrow == "with_borrow":
        return "borrow"
    return "unlimited"


def _matches_carry_mode(operation: str, left: int, right: int, mode: CarryMode, config: MathConfig | None = None) -> bool:
    if operation == "add":
        add_mode = _add_carry_mode(config) if config is not None else (
            "no_carry" if mode == "no_carry" else ("carry" if mode == "with_carry" else "unlimited")
        )
        if add_mode == "no_carry":
            return not has_carry(left, right)
        if add_mode == "carry":
            return has_carry(left, right)
        return True
    if operation == "subtract":
        sub_mode = _sub_borrow_mode(config) if config is not None else (
            "no_borrow" if mode == "no_borrow" else ("borrow" if mode == "with_borrow" else "unlimited")
        )
        if sub_mode == "no_borrow":
            return not has_borrow(left, right)
        if sub_mode == "borrow":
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
        if result_min <= answer <= result_max and _matches_carry_mode(operation, left, right, config.carry_borrow, config):
            return Question(0, operation, left, right, answer)

    if operation == "subtract":
        left = rng.randint(left_min, left_max)
        right = rng.randint(right_min, right_max)
        if left < right:
            left, right = right, left
        answer = left - right
        if answer >= 0 and result_min <= answer <= result_max and _matches_carry_mode(operation, left, right, config.carry_borrow, config):
            return Question(0, operation, left, right, answer)

    if operation == "multiply":
        left = rng.randint(left_min, left_max)
        right = rng.randint(right_min, right_max)
        answer = left * right
        if result_min <= answer <= result_max:
            return Question(0, operation, left, right, answer)

    if operation == "divide":
        right = rng.randint(right_min, right_max)
        if right == 0:
            return None
        # Pick the quotient inside the feasible interval so that left stays
        # within the operand digit range instead of rejecting on random draws.
        quotient_min = max(1, result_min)
        quotient_max = min(left_max // right, result_max)
        if quotient_max < quotient_min:
            return None
        quotient = rng.randint(quotient_min, quotient_max)
        left = quotient * right
        remainder = 0
        if config.division_mode == "remainder_allowed":
            room = left_max - left
            if room > 0:
                remainder = rng.randint(0, min(right - 1, room))
                left += remainder
        if right != 0 and result_min <= quotient <= result_max and left <= left_max:
            return Question(0, operation, left, right, quotient, remainder)
    return None


def _expanded_result_range(config: MathConfig, operation: str) -> tuple[int, int] | None:
    """Return a digit-feasible result range when the grade cap is the blocker.

    The mini program lets the user pick any operand digit width; a grade-level
    cap (for example grade 1 products within 100) can make that choice
    impossible. Only widen when the caller did not pass an explicit range.
    """
    if config.result_range:
        return None
    digits = normalize_digits(config)
    max_operand = (10 ** max(digits)) - 1
    if operation == "add":
        operation_max = max_operand * 2
    elif operation == "multiply":
        operation_max = max_operand * max_operand
    else:
        operation_max = max_operand
    grade_min, grade_max = GRADE_RULES[config.grade]["result_range"]
    high = max(operation_max, grade_max)
    return (grade_min, high)


def _carry_relaxed(config: MathConfig) -> MathConfig:
    return replace(config, add_carry="unlimited", subtract_borrow="unlimited", carry_borrow="mixed")


def _try_generate(
    operation: Operation,
    rng: random.Random,
    digits: tuple[int, ...],
    cfg: MathConfig,
    seen: set[tuple],
    *,
    dedupe: bool,
    attempts: int,
) -> Question | None:
    for _ in range(attempts):
        candidate = generate_question(operation, rng, digits, cfg)
        if candidate is None:
            continue
        key = (candidate.operation, candidate.left, candidate.right)
        if dedupe and key in seen:
            continue
        if dedupe:
            seen.add(key)
        return candidate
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

    # Balanced operation assignment: every selected operation appears floor/ceil
    # (count / operation_count) times, then the sequence is shuffled so that
    # different operation types are evenly mixed through the worksheet.
    operations = list(dict.fromkeys(config.operations))
    sequence: list[str] = []
    while len(sequence) < config.count:
        round_ops = operations[:]
        rng.shuffle(round_ops)
        sequence.extend(round_ops)
    sequence = sequence[: config.count]
    rng.shuffle(sequence)

    attempts_per_strategy = 300
    for slot_index, operation in enumerate(sequence):
        expanded_range = _expanded_result_range(config, operation)
        relaxed = _carry_relaxed(config)
        # Progressive relaxation: keep the user's constraints whenever the pool
        # is large enough; widen the grade result cap or allow repeats only when
        # the requested rule combination cannot fill the requested count.
        strategies: list[tuple[MathConfig, bool]] = [(config, True)]
        if expanded_range is not None:
            strategies.append((replace(config, result_range=expanded_range), True))
        strategies.append((config, False))
        strategies.append((relaxed, True))
        if expanded_range is not None:
            strategies.append((replace(relaxed, result_range=expanded_range), True))
        strategies.append((relaxed, False))
        if expanded_range is not None:
            strategies.append((replace(relaxed, result_range=expanded_range), False))

        found: Question | None = None
        for cfg, want_dedupe in strategies:
            use_dedupe = bool(config.deduplicate and want_dedupe)
            found = _try_generate(
                operation,
                rng,
                digits,
                cfg,
                seen,
                dedupe=use_dedupe,
                attempts=attempts_per_strategy,
            )
            if found is not None:
                break
        if found is None:
            return GenerationFailure(
                "NO_VALID_QUESTIONS",
                "当前规则组合无法生成足量题目，请放宽数字位数、进退位、结果范围或减少题量。",
            )
        questions.append(
            Question(slot_index + 1, found.operation, found.left, found.right, found.answer, found.remainder)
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
