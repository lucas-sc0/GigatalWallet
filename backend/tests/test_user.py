# backend/tests/test_user.py
from fastapi.testclient import TestClient
from app.main import app
from app.routers import user
from app.models import User

def test_get_user(override_get_db, db):
    app.dependency_overrides[user.get_db] = override_get_db

    u = User(email="test@example.com", name="Test User")
    db.add(u)
    db.commit()
    db.refresh(u)

    client = TestClient(app)
    res = client.get(f"/api/user/{u.id}")
    assert res.status_code == 200
    assert res.json()["email"] == "test@example.com"

    app.dependency_overrides = {}
