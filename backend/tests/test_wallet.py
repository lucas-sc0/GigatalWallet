from uuid import UUID
from app.models import User

def make_user(db_session, **kwargs):
    u = User(**kwargs)
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u

def test_create_wallet_for_existing_user(client, db_session):
    u = make_user(db_session, email="bob@example.com", name="Bob")
    r = client.post(f"/api/wallet?owner_user_id={u.id}&type=customer")
    assert r.status_code in (200, 201), r.text
    w = r.json()
    UUID(w["id"])  # parses => valid UUID
    assert w["owner_user_id"] == str(u.id)
    assert w["type"] == "customer"
    assert w["currency"] == "SGD"
    assert w["status"] == "active"

    # get wallet
    r2 = client.get(f"/api/wallet/{w['id']}")
    assert r2.status_code == 200
    assert r2.json()["id"] == w["id"]

def test_create_wallet_wrong_user_returns_400(client):
    ghost = "00000000-0000-0000-0000-000000000000"
    r = client.post(f"/api/wallet?owner_user_id={ghost}&type=customer")
    assert r.status_code == 400
    assert "not found" in r.json()["detail"].lower()

def test_create_wallet_with_non_uuid_returns_422(client):
    r = client.post("/api/wallet?owner_user_id=1&type=customer")
    assert r.status_code == 422  # FastAPI validates UUID query param
