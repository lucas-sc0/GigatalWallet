from app.models import User

def make_user(db_session, **kwargs):
    u = User(**kwargs)
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u

def test_get_user_existing(client, db_session):
    u = make_user(db_session, email="alice@example.com", name="Alice", phone="1234")
    r = client.get(f"/api/user/{u.id}")
    assert r.status_code == 200
    j = r.json()
    assert j["email"] == "alice@example.com"
    assert j["name"] == "Alice"
    assert j["phone"] == "1234"

def test_get_user_404(client):
    r = client.get("/api/user/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
