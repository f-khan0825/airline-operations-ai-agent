from fastapi.testclient import TestClient

from app.main import app


def test_dashboard_and_assets():
    client = TestClient(app)
    page = client.get("/")
    assert page.status_code == 200
    assert "BaggageOps" in page.text
    assert "AI case assistant" in page.text
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    # The real secret file must never be served by the static mount.
    assert client.get("/static/.env").status_code == 404
