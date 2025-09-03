import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.models import User, Wallet

def test_create_and_get_wallet(override_get_db, db):
    app.dependency_overrides = {}
    app.dependency_overrides["app.database.get_db"] = override_get_db
    client = TestClient(app)

    # 1. Create a test user
    test_user = User(id=uuid.uuid4(), email="wallettest@example.com", name="Wallet Tester")
    db.add(test_user)
    db.commit()
    db.refresh(test_user)

    # 2. Create a wallet
    res = client.post("/api/wallet", params={"owner_user_id": str(test_user.id)})
    assert res.status_code == 200
    data = res.json()
    assert data["owner_user_id"] == str(test_user.id)
    assert data["type"] == "customer"
    assert data["currency"] == "SGD"
    assert data["status"] == "active"

    wallet_id = data["id"]

    # 3. Fetch the wallet by ID
    res = client.get(f"/api/wallet/{wallet_id}")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == wallet_id
    assert data["owner_user_id"] == str(test_user.id)

def test_create_wallet_invalid_user(override_get_db):
    app.dependency_overrides = {}
    app.dependency_overrides["app.database.get_db"] = override_get_db
    client = TestClient(app)

    # Use random UUID for non-existent user
    random_user_id = str(uuid.uuid4())
    res = client.post("/api/wallet", params={"owner_user_id": random_user_id})
    assert res.status_code == 400
    assert res.json()["detail"] == "owner_user_id not found"
