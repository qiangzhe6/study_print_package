from fastapi.testclient import TestClient

from app.main import app


def test_print_create_and_download():
    client = TestClient(app)
    payload = {
        "title": "测试口算",
        "grade": "三年级",
        "questions": [
            {"number": 1, "operation": "add", "left": 12, "right": 8, "answer": 20, "remainder": 0},
            {"number": 2, "operation": "divide", "left": 17, "right": 5, "answer": 3, "remainder": 2},
        ],
        "include_answer_sheet": True,
    }
    created = client.post("/api/v1/prints", json=payload)
    assert created.status_code == 200
    body = created.json()
    assert body["status"] == "completed"

    downloaded = client.get(body["download_url"])
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"].startswith("application/pdf")
    assert downloaded.content.startswith(b"%PDF-")
