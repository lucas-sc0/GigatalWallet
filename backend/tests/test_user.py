# backend/tests/test_user.py
def test_get_user_existing(client, make_user):
    u = make_user(email="alice@example.com", name="Alice", phone="1234")
    r = client.get(f"/api/user/{u.id}")
    assert r.status_code == 200
    j = r.json()
    assert j["email"] == "alice@example.com"
    assert j["name"] == "Alice"
    assert j["phone"] == "1234"

def test_get_user_404(client):
    r = client.get("/api/user/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
