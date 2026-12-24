from app.services.math_engine import (
    GenerationFailure, MathConfig, generate_math, has_borrow, has_carry,
)


def generate(**kwargs):
    base = dict(grade=3, operations=("add",), count=20, operand_digits=(1, 2), seed=2026)
    base.update(kwargs)
    return generate_math(MathConfig(**base))


def test_addition_answers_and_no_carry():
    result = generate(carry_borrow="no_carry")
    assert not isinstance(result, GenerationFailure)
    assert len(result) == 20
    for q in result:
        assert q.operation == "add"
        assert q.answer == q.left + q.right
        assert not has_carry(q.left, q.right)


def test_subtraction_answers_and_no_borrow():
    result = generate(operations=("subtract",), carry_borrow="no_borrow")
    assert not isinstance(result, GenerationFailure)
    for q in result:
        assert q.left >= q.right
        assert q.answer == q.left - q.right
        assert q.answer >= 0
        assert not has_borrow(q.left, q.right)


def test_with_borrow_and_with_carry():
    carry = generate(operations=("add",), operand_digits=(2,), count=20, carry_borrow="with_carry")
    borrow = generate(operations=("subtract",), operand_digits=(2,), count=20, carry_borrow="with_borrow")
    assert not isinstance(carry, GenerationFailure)
    assert not isinstance(borrow, GenerationFailure)
    assert any(has_carry(q.left, q.right) for q in carry)
    assert any(has_borrow(q.left, q.right) for q in borrow)


def test_multiplication_answers():
    result = generate(operations=("multiply",), count=50)
    assert not isinstance(result, GenerationFailure)
    assert len(result) == 50
    assert all(q.answer == q.left * q.right for q in result)


def test_integer_division_has_no_remainder_and_nonzero_divisor():
    result = generate(operations=("divide",), count=30, operand_digits=(1, 2), division_mode="integer_only")
    assert not isinstance(result, GenerationFailure)
    for q in result:
        assert q.right != 0
        assert q.left % q.right == 0
        assert q.answer == q.left // q.right
        assert q.remainder == 0


def test_remainder_division_is_explicit():
    result = generate(operations=("divide",), count=30, operand_digits=(1,), division_mode="remainder_allowed")
    assert not isinstance(result, GenerationFailure)
    for q in result:
        quotient, remainder = divmod(q.left, q.right)
        assert q.answer == quotient
        assert q.remainder == remainder
        assert 0 <= remainder < q.right


def test_zero_and_negative_answers_are_allowed_only_for_zero_negative_subtraction_rule():
    zero = generate(operations=("subtract",), result_range=(0, 0), operand_digits=(1,), count=5)
    assert not isinstance(zero, GenerationFailure)
    assert all(q.answer == 0 for q in zero)


def test_deduplicate_and_stable_seed():
    config_kwargs = dict(grade=3, operations=("add",), count=20, operand_digits=(1,), seed=123, deduplicate=True)
    first = generate_math(MathConfig(**config_kwargs))
    second = generate_math(MathConfig(**config_kwargs))
    assert first == second
    assert not isinstance(first, GenerationFailure)
    keys = {(q.operation, q.left, q.right) for q in first}
    assert len(keys) == len(first)


def test_independent_operand_digit_widths_for_all_operations():
    cases = [
        dict(operations=("add",), left_digits=1, right_digits=2, count=30),
        dict(operations=("subtract",), left_digits=2, right_digits=1, count=30),
        dict(operations=("multiply",), left_digits=2, right_digits=3, count=30),
        dict(operations=("divide",), left_digits=2, right_digits=1, count=30),
    ]
    for kwargs in cases:
        result = generate_math(MathConfig(grade=4, seed=2026, **kwargs))
        assert not isinstance(result, GenerationFailure), kwargs
        assert len(result) == kwargs["count"]
        left_min, left_max = (1, 9) if kwargs["left_digits"] == 1 else (10 ** (kwargs["left_digits"] - 1), 10 ** kwargs["left_digits"] - 1)
        right_min, right_max = (1, 9) if kwargs["right_digits"] == 1 else (10 ** (kwargs["right_digits"] - 1), 10 ** kwargs["right_digits"] - 1)
        for q in result:
            assert left_min <= q.left <= left_max, q
            assert right_min <= q.right <= right_max, q
            assert q.operation == kwargs["operations"][0]


def test_fixed_width_subtraction_rejects_widths_that_cannot_be_nonnegative():
    result = generate_math(MathConfig(
        grade=3,
        operations=("subtract",),
        count=5,
        left_digits=1,
        right_digits=2,
        seed=1,
    ))
    assert isinstance(result, GenerationFailure)
    assert result.code == "NO_VALID_QUESTIONS"


def test_invalid_grade_and_count_return_failure():
    bad_grade = generate_math(MathConfig(grade=7, operations=("add",), count=20))
    bad_count = generate_math(MathConfig(grade=3, operations=("add",), count=51))
    assert isinstance(bad_grade, GenerationFailure)
    assert isinstance(bad_count, GenerationFailure)


def test_extreme_narrow_configuration_returns_no_valid_questions():
    result = generate_math(MathConfig(
        grade=1,
        operations=("divide",),
        count=50,
        operand_digits=(1,),
        division_mode="integer_only",
        result_range=(999, 1000),
        deduplicate=True,
        seed=1,
    ))
    assert isinstance(result, GenerationFailure)
    assert result.code == "NO_VALID_QUESTIONS"
    assert "放宽" in result.message


def test_balanced_operation_distribution_and_separate_carry_borrow_controls():
    result = generate(
        operations=("add", "subtract", "multiply"),
        count=20,
        operand_digits=(1, 2),
        seed=7,
    )
    assert not isinstance(result, GenerationFailure)
    counts = {op: sum(1 for q in result if q.operation == op) for op in ("add", "subtract", "multiply")}
    assert max(counts.values()) - min(counts.values()) <= 1
    assert sum(counts.values()) == 20

    controlled = generate(
        grade=3,
        operations=("add", "subtract"),
        count=20,
        operand_digits=(2,),
        add_carry="no_carry",
        subtract_borrow="borrow",
        seed=11,
    )
    assert not isinstance(controlled, GenerationFailure)
    adds = [q for q in controlled if q.operation == "add"]
    subs = [q for q in controlled if q.operation == "subtract"]
    assert len(adds) == len(subs) == 10
    assert all(not has_carry(q.left, q.right) for q in adds)
    assert all(has_borrow(q.left, q.right) for q in subs)


def test_mini_presets_never_fail_when_rules_are_tight_or_impossible():
    cases = [
        dict(grade=1, operations=("add",), count=50, operand_digits=(1,), add_carry="carry", seed=5),
        dict(grade=1, operations=("subtract",), count=20, operand_digits=(1,), subtract_borrow="borrow", seed=5),
        dict(grade=1, operations=("multiply",), count=20, operand_digits=(2,), seed=5),
        dict(grade=1, operations=("multiply",), count=20, operand_digits=(3,), seed=5),
        dict(grade=1, operations=("divide",), count=50, operand_digits=(1,), seed=5),
        dict(
            grade=1,
            operations=("add", "subtract"),
            count=50,
            operand_digits=(1,),
            add_carry="carry",
            subtract_borrow="borrow",
            seed=5,
        ),
    ]
    for kwargs in cases:
        result = generate_math(MathConfig(**kwargs))
        assert not isinstance(result, GenerationFailure), kwargs
        assert len(result) == kwargs["count"]
        for q in result:
            if q.operation == "add":
                assert q.answer == q.left + q.right
            elif q.operation == "subtract":
                assert q.left >= q.right and q.answer == q.left - q.right
            elif q.operation == "multiply":
                assert q.answer == q.left * q.right
            else:
                quotient, remainder = divmod(q.left, q.right)
                assert q.right != 0 and q.answer == quotient and q.remainder == remainder

    carry_only = generate_math(MathConfig(**cases[0]))
    assert all(has_carry(q.left, q.right) for q in carry_only)
    widened = generate_math(MathConfig(**cases[2]))
    assert all(q.answer >= 100 for q in widened)
    assert any(q.answer > 100 for q in widened)
