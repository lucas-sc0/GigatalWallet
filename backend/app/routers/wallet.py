from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Wallet, User

router = APIRouter(prefix="/api/wallet", tags=["wallet"])

@router.post("")
def create_wallet(
    owner_user_id: str,
    type: str = "customer",
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    # Ensure caller can only create wallet for themselves
    if not x_user_id or x_user_id != owner_user_id:
        raise HTTPException(403, "cannot create wallet for another user")
    if not db.get(User, owner_user_id):
        raise HTTPException(400, "owner_user_id not found")
    w = Wallet(owner_user_id=owner_user_id, type=type)
    db.add(w); db.commit(); db.refresh(w)
    return {"id": str(w.id), "owner_user_id": str(w.owner_user_id), "type": w.type, "currency": w.currency, "status": w.status}

@router.get("/{wallet_id}")
def get_wallet(wallet_id: str, db: Session = Depends(get_db)):
    w = db.get(Wallet, wallet_id)
    if not w: raise HTTPException(404, "wallet not found")
    return {"id": str(w.id), "owner_user_id": str(w.owner_user_id), "type": w.type, "currency": w.currency, "status": w.status}
