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


def test_math_generate_api_rejects_empty_operations():
    response = TestClient(app).post("/api/v1/math/generate", json={
        "grade": 3,
        "operations": [],
        "count": 10,
    })
    assert response.status_code == 422
