from app.database import SessionLocal
from app.models import User, Wallet
db = SessionLocal()
try:
    u = User(email="alice@example.com", name="Alice")
    db.add(u); db.flush()
    w = Wallet(owner_user_id=u.id, type="customer")
    db.add(w); db.commit()
    print("Seeded user:", u.id, "wallet:", w.id)
finally:
    db.close()
