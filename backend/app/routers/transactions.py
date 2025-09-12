from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from uuid import UUID as UUID_t
from decimal import Decimal

from ..deps.auth import get_current_user, get_db, TokenUser, require_roles
from .. import schemas
from ..schemas import SendRequest, SendResponse
from decimal import Decimal, ROUND_HALF_UP

router = APIRouter()

@router.get("/transactions", response_model=list[schemas.TxnHistoryItem])
def list_my_transactions(
    limit: int = 50,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("customer", "merchant", "admin")),
):
    rows = db.execute(
        text("SELECT * FROM user_txn_history(:uid, :lim)"),
        {"uid": user.sub, "lim": max(1, min(limit, 200))},
    ).mappings().all()
    # RLS may hide the counterparty wallet -> names/emails may be null; that's expected.
    return [dict(r) for r in rows]

@router.post("/transactions", response_model=SendResponse)
def create_transaction(
    payload: SendRequest,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("customer")),
):
    # Validate currencies of wallets and ownership via queries
    src = db.execute(
        text("SELECT id, owner_user_id, currency FROM wallet WHERE id = :id"),
        {"id": str(payload.from_wallet_id)},
    ).mappings().first()
    if not src or str(src["owner_user_id"]) != str(UUID_t(user.sub)):
        raise HTTPException(status_code=404, detail="Source wallet not found")

    dst = db.execute(
        text("SELECT id, currency FROM wallet WHERE id = :id"),
        {"id": str(payload.to_wallet_id)},
    ).mappings().first()
    if not dst:
        raise HTTPException(status_code=404, detail="Destination wallet not found")

    if src["currency"] != payload.currency or dst["currency"] != payload.currency:
        raise HTTPException(status_code=400, detail="Currency mismatch")

    # Amount in cents (BIGINT)
    amount = Decimal(str(payload.amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amount_cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if amount_cents <= 0:
        raise HTTPException(status_code=400, detail="Amount must be > 0")

    # Use DB function to post double-entry and return txn id
    try:
        tx_id = db.execute(
            text("SELECT send_between_wallets(:src, :dst, :cents, :cur, :by)"),
            {
                "src": str(payload.from_wallet_id),
                "dst": str(payload.to_wallet_id),
                "cents": amount_cents,
                "cur": payload.currency,
                "by": str(UUID_t(user.sub)),
            },
        ).scalar()
        db.commit()
    except Exception as e:
        db.rollback()
        # Return a client error with the DB message for common cases
        msg = str(e)
        raise HTTPException(status_code=400, detail=msg)

    # Updated balances (return as Decimal currency)
    from_cents = db.execute(
        text("SELECT wallet_balance(:wid)"),
        {"wid": str(payload.from_wallet_id)},
    ).scalar() or 0
    to_cents = db.execute(
        text("SELECT wallet_balance(:wid)"),
        {"wid": str(payload.to_wallet_id)},
    ).scalar() or 0

    return {
        "tx_id": tx_id,
        "from_wallet_balance": Decimal(from_cents) / Decimal(100),
        "to_wallet_balance": Decimal(to_cents) / Decimal(100),
    }
