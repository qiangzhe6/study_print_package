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
