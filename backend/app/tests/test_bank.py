# Dummy test 
from fastapi.testclient import TestClient
from app.main import app
from app.routers import bank

client = TestClient(app)


def setup_function():
    # reset in-memory store before each test
    bank.ACCOUNTS.clear()


def test_transfer_happy_path():
    # create two accounts
    r = client.post("/api/accounts", json={"id": "a1", "balance": 100.0})
    assert r.status_code == 201
    r = client.post("/api/accounts", json={"id": "a2", "balance": 50.0})
    assert r.status_code == 201

    # transfer 30 from a1 to a2
    r = client.post("/api/transfer", json={"from_account": "a1", "to_account": "a2", "amount": 30})
    assert r.status_code == 200
    assert r.json().get("status") == "ok"

    ra = client.get("/api/accounts/a1")
    rb = client.get("/api/accounts/a2")
    assert ra.json()["balance"] == 70.0
    assert rb.json()["balance"] == 80.0


def test_transfer_insufficient_funds():
    bank.ACCOUNTS.clear()
    client.post("/api/accounts", json={"id": "a1", "balance": 10.0})
    client.post("/api/accounts", json={"id": "a2", "balance": 5.0})

    r = client.post("/api/transfer", json={"from_account": "a1", "to_account": "a2", "amount": 50})
    assert r.status_code == 400
    assert "insufficient" in r.json().get("detail", "").lower()
