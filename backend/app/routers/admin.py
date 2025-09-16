from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import require_roles, TokenUser, get_db

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/ping")
def admin_ping(user: TokenUser = Depends(require_roles("admin"))):
    return {"ok": True, "role": "admin", "sub": user.sub}


@router.get("/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("admin")),
):
    rows = db.execute(
        text("SELECT * FROM admin_wallets_overview(:lim)"),
        {"lim": 100000},
    ).mappings().all()
    # Role counts from persisted roles (set during /bootstrap)
    role_counts = db.execute(
        text(
            "SELECT role, COUNT(DISTINCT user_id) AS ct FROM app_user_role WHERE role IN ('customer','merchant','admin') GROUP BY role"
        )
    ).mappings().all()
    counts = {r["role"]: int(r["ct"]) for r in role_counts}

    return {
        "total_customers": counts.get("customer", 0),
        "total_merchants": counts.get("merchant", 0),
        "total_admins": counts.get("admin", 0),
        "wallets": rows,
    }
