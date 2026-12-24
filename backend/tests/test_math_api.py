from fastapi.testclient import TestClient

from app.main import app


def test_math_generate_api_returns_answers_and_is_stable():
    client = TestClient(app)
    payload = {
        "grade": 3,
        "operations": ["add", "subtract"],
        "count": 10,
        "operand_digits": [1, 2],
        "difficulty": "basic",
        "carry_borrow": "mixed",
        "division_mode": "integer_only",
        "deduplicate": True,
        "seed": 99,
    }
    first = client.post("/api/v1/math/generate", json=payload)
    second = client.post("/api/v1/math/generate", json=payload)
    assert first.status_code == 200
    assert first.json() == second.json()
    assert len(first.json()) == 10


def test_math_generate_api_supports_independent_operand_digits():
    client = TestClient(app)
    payload = {
        "grade": 3,
        "operations": ["add"],
        "count": 10,
        "left_digits": 1,
        "right_digits": 2,
        "deduplicate": True,
        "seed": 99,
    }
    response = client.post("/api/v1/math/generate", json=payload)
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 10
    assert all(1 <= item["left"] <= 9 for item in items)
    assert all(10 <= item["right"] <= 99 for item in items)
    assert all(item["answer"] == item["left"] + item["right"] for item in items)


def test_math_generate_api_rejects_invalid_operand_digits():
    response = TestClient(app).post("/api/v1/math/generate", json={
        "grade": 3,
        "operations": ["add"],
        "left_digits": 4,
        "right_digits": 1,
    })
    assert response.status_code == 422


def test_math_generate_api_rejects_empty_operations():
    response = TestClient(app).post("/api/v1/math/generate", json={
        "grade": 3,
        "operations": [],
        "count": 10,
    })
    assert response.status_code == 422
