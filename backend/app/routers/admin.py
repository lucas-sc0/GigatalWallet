from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import require_roles, TokenUser, get_db

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/ping")
def admin_ping(user: TokenUser = Depends(require_roles("admin", "regulator"))):
    return {"ok": True, "roles": user.roles, "sub": user.sub}


@router.get("/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("admin", "regulator")),
):
    rows = db.execute(
        text("SELECT * FROM admin_wallets_overview(:lim)"),
        {"lim": 100000},
    ).mappings().all()
    wallets = [dict(r) for r in rows]

    # Role counts from persisted roles (set during /bootstrap)
    role_counts = db.execute(
        text(
            "SELECT role, COUNT(DISTINCT user_id) AS ct FROM app_user_role WHERE role IN ('customer','merchant','admin','regulator') GROUP BY role"
        )
    ).mappings().all()
    counts = {r["role"]: int(r["ct"]) for r in role_counts}

    is_regulator = "regulator" in user.roles
    for wallet in wallets:
        if is_regulator:
            wallet["sensitive_redacted"] = False
        else:
            wallet["wallet_id"] = None
            wallet["balance_cents"] = None
            wallet["sensitive_redacted"] = True

    return {
        "total_customers": counts.get("customer", 0),
        "total_merchants": counts.get("merchant", 0),
        "total_admins": counts.get("admin", 0),
        "total_regulators": counts.get("regulator", 0),
        "wallets": wallets,
    }
