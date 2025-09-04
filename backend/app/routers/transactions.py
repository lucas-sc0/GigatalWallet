from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import insert, text
from datetime import datetime, timezone
import uuid
from uuid import UUID
from ..deps.auth import get_db, TokenUser, get_current_user
from .. import models, schemas

router = APIRouter(prefix="/transactions", tags=["transactions"])

@router.post("", response_model=schemas.TxnOut)
def create_txn(
    body: schemas.TxnCreate,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    # Validate ownership of src wallet
    src = db.query(models.Wallet).filter(models.Wallet.id == body.src_wallet_id).first()
    # Validate that the token subject matches the wallet owner
    try:
        owner_uuid = UUID(user.sub)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user id in token")
    if not src or src.owner_user_id != owner_uuid:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your source wallet")    
    # Quick currency check
    if src.currency is None:
        raise HTTPException(status_code=400, detail="Source wallet has no currency set")

    txn_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    # Insert transaction
    db.execute(text("""
        INSERT INTO transaction (id, src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, created_at)
        VALUES (:id, :src, :dst, :amt, :ccy, 'completed', :by, :ts)
    """), {"id": txn_id, "src": body.src_wallet_id, "dst": body.dst_wallet_id, "amt": body.amount_cents, "ccy": src.currency, "by": user.sub, "ts": now})

    # Insert double-entry (debit src, credit dst)
    # For simplicity, use first account of each wallet
    src_account = db.execute(text("SELECT id FROM account WHERE wallet_id=:w LIMIT 1"), {"w": body.src_wallet_id}).scalar()
    dst_account = db.execute(text("SELECT id FROM account WHERE wallet_id=:w LIMIT 1"), {"w": body.dst_wallet_id}).scalar()
    if not src_account or not dst_account:
        raise HTTPException(status_code=400, detail="Missing accounts for wallets")

    db.execute(text("""
        INSERT INTO ledger_entry (id, txn_id, account_id, amount_cents, direction, created_at)
        VALUES (:id1, :tx, :acc1, :amt, 'debit', :ts), (:id2, :tx, :acc2, :amt, 'credit', :ts)
    """), {"id1": str(uuid.uuid4()), "id2": str(uuid.uuid4()), "tx": txn_id, "acc1": src_account, "acc2": dst_account, "amt": body.amount_cents, "ts": now})

    db.commit()
    return {"id": txn_id, "status": "completed"}
