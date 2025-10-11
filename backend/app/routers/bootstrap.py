from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import get_db, TokenUser, get_current_user

router = APIRouter(prefix="", tags=["bootstrap"])

@router.post("/bootstrap")
def bootstrap(db: Session = Depends(get_db), user: TokenUser = Depends(get_current_user)):
    allowed_roles = ("External Auditor", "admin", "merchant", "customer")
    effective_roles = [r for r in (user.roles or []) if r in allowed_roles]
    primary_role = effective_roles[0] if effective_roles else None

    # Ensure user + default wallet exists
    db.execute(
        text("SELECT ensure_user_and_wallet(CAST(:uid AS uuid), :email)"),
        {"uid": user.sub, "email": user.email},
    )

    # Persist the primary role for admin analytics (keeps counts exclusive)
    if primary_role:
        db.execute(
            text("SELECT ensure_user_roles(CAST(:uid AS uuid), ARRAY[CAST(:role AS TEXT)])"),
            {"uid": user.sub, "role": primary_role},
        )
    else:
        db.execute(
            text("SELECT ensure_user_roles(CAST(:uid AS uuid), ARRAY[]::TEXT[])"),
            {"uid": user.sub},
        )

    # Align wallet type only for wallet-bearing roles
    desired = None
    if primary_role == "External Auditor":
        desired = "External Auditor"
    elif primary_role == "admin":
        desired = "admin"
    elif primary_role == "merchant":
        desired = "merchant"
    elif primary_role == "customer" or primary_role is None:
        desired = "customer"

    if desired:
        db.execute(
            text("SELECT ensure_wallet_type(CAST(:uid AS uuid), CAST(:t AS TEXT))"),
            {"uid": user.sub, "t": desired},
        )

    db.commit()
    return {"ok": True}
