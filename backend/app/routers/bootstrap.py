from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import get_db, TokenUser, get_current_user

router = APIRouter(prefix="", tags=["bootstrap"])

@router.post("/bootstrap")
def bootstrap(db: Session = Depends(get_db), user: TokenUser = Depends(get_current_user)):
    # Ensure user + default wallet exists
    db.execute(
        text("SELECT ensure_user_and_wallet(CAST(:uid AS uuid), :email)"),
        {"uid": user.sub, "email": user.email},
    )
    # Persist roles for admin analytics (map Keycloak roles -> DB table)
    roles = [r for r in (user.roles or []) if r in ("customer", "merchant", "admin")]
    if roles:
        roles_literal = "{" + ",".join(roles) + "}"
        db.execute(
            text("SELECT ensure_user_roles(CAST(:uid AS uuid), CAST(:roles AS TEXT[]))"),
            {"uid": user.sub, "roles": roles_literal},
        )
    # Ensure wallet type matches primary role (prefer merchant > admin > customer)
    desired = "customer"
    if "merchant" in roles:
        desired = "merchant"
    elif "admin" in roles:
        desired = "admin"
    db.execute(
        text("SELECT ensure_wallet_type(CAST(:uid AS uuid), CAST(:t AS TEXT))"),
        {"uid": user.sub, "t": desired},
    )
    db.commit()
    return {"ok": True}
