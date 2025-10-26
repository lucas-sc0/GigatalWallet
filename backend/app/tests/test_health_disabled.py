from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_positive():
    """Positive case: /api/health returns 200 and expected body."""
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

# This test was disabled to avoid pytest module name collisions with
# backend/tests/test_health.py. Keep a copy here for reference.
