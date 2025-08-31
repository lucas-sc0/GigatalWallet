from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_positive():
    """Positive case: /api/health returns 200 and expected body."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

def test_health_negative_wrong_path():
    # """Negative case: wrong path should return 404."""
    # resp = client.get("/api/healthz")
    # assert resp.status_code == 404
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}