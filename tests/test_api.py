from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_cases():
    response = client.get("/cases")
    assert response.status_code == 200
    assert len(response.json()) == 4


def test_filter_cases():
    response = client.get("/cases", params={"status": "delayed"})
    assert response.status_code == 200
    assert [case["case_id"] for case in response.json()] == ["BAG-1001"]


def test_get_case():
    response = client.get("/cases/bag-1001")
    assert response.status_code == 200
    assert response.json()["status"] == "delayed"


def test_unknown_case():
    assert client.get("/cases/unknown").status_code == 404


def test_invalid_case_status():
    assert client.get("/cases?status=invalid").status_code == 422


def test_policy_filter():
    response = client.get("/policies?category=unlocated")
    assert response.status_code == 200
    assert response.json()[0]["policy_id"] == "POL-003"
    assert "Human approval" in response.json()[0]["text"]


def test_get_policy():
    assert client.get("/policies/POL-002").json()["category"] == "damaged"


def test_unknown_policy():
    assert client.get("/policies/unknown").status_code == 404
