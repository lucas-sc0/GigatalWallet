from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import get_db, TokenUser, get_current_user

router = APIRouter(prefix="", tags=["bootstrap"])

@router.post("/bootstrap")
def bootstrap(db: Session = Depends(get_db), user: TokenUser = Depends(get_current_user)):
    db.execute(
        text("SELECT ensure_user_and_wallet(CAST(:uid AS uuid), :email)"),
        {"uid": user.sub, "email": user.email},
    )
    db.commit()
    return {"ok": True}
