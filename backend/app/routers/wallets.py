from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from uuid import UUID as UUID_t

from ..deps.auth import get_db, TokenUser, get_current_user
from .. import models, schemas

router = APIRouter(prefix="/wallets", tags=["wallets"])

@router.get("", response_model=list[schemas.WalletOut])
def list_my_wallets(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    owner_uuid = UUID_t(user.sub)  # <-- parse once
    rows = (
        db.query(models.Wallet)
          .filter(models.Wallet.owner_user_id == owner_uuid)
          .all()
    )
    return rows


@router.get("/{wallet_id}/balance", response_model=schemas.BalanceOut)
def get_wallet_balance(
    wallet_id: UUID_t,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    w = db.get(models.Wallet, wallet_id)
    if not w or w.owner_user_id != UUID_t(user.sub):
        raise HTTPException(status_code=404, detail="Wallet not found")

    cents = db.execute(
        text("SELECT wallet_balance(:wid)"),
        {"wid": str(wallet_id)},
    ).scalar() or 0
    # Return decimal currency value
    from decimal import Decimal
    return {"wallet_id": wallet_id, "currency": w.currency, "balance": Decimal(cents) / Decimal(100)}
