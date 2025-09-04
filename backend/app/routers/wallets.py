from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..deps.auth import get_db, TokenUser, get_current_user   # <-- import get_current_user
from .. import models, schemas
from uuid import UUID

router = APIRouter(prefix="/wallets", tags=["wallets"])

@router.get("", response_model=list[schemas.WalletOut])
def list_my_wallets(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(get_current_user),              # <-- use the dependency
):
    owner_uuid = UUID(user.sub)  # <-- parse once
    rows = (
        db.query(models.Wallet)
          .filter(models.Wallet.owner_user_id == owner_uuid)
          .all()
    )
    return rows
