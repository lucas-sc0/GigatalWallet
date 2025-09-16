from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import require_roles, TokenUser, get_db

router = APIRouter(prefix="/merchant", tags=["merchant"])


@router.get("/ping")
def merchant_ping(user: TokenUser = Depends(require_roles("merchant"))):
    return {"ok": True, "role": "merchant", "sub": user.sub}


@router.get("/dashboard")
def merchant_dashboard(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("merchant", "admin")),
):
    # Wallets owned by this merchant
    my_wallet_ids = set(db.execute(
        text("SELECT id FROM wallet WHERE owner_user_id = :uid"),
        {"uid": user.sub},
    ).scalars().all())

    # Pull sufficiently large history via SECURITY DEFINER helper
    rows = db.execute(
        text("SELECT * FROM user_txn_history(:uid, :lim)"),
        {"uid": user.sub, "lim": 100000},
    ).mappings().all()

    # Incoming transactions to merchant wallets (exclude initial top-ups: src_user_id is NULL)
    incoming = [r for r in rows if r.get("dst_wallet_id") in my_wallet_ids and r.get("src_user_id")]

    # Aggregate by customer (src_user_id)
    agg: dict[str, dict] = {}
    total_cents = 0
    for r in incoming:
        uid = str(r.get("src_user_id"))
        cents = int(r.get("amount_cents") or 0)
        total_cents += cents
        a = agg.setdefault(uid, {
            "user_id": uid,
            "email": r.get("src_email"),
            "name": r.get("src_name"),
            "tx_count": 0,
            "total_amount_cents": 0,
            "last_tx_at": None,
        })
        a["tx_count"] += 1
        a["total_amount_cents"] += cents
        ts = r.get("created_at")
        if ts and (a["last_tx_at"] is None or ts > a["last_tx_at"]):
            a["last_tx_at"] = ts

    customers = sorted(agg.values(), key=lambda x: (-(x["total_amount_cents"]), x["user_id"]))

    # Best-effort currency (assume single for now, defaults to SGD)
    currency = "SGD"
    for r in rows:
        if r.get("currency"):
            currency = r["currency"]
            break

    return {
        "total_customers": len(customers),
        "total_profit_cents": total_cents,
        "currency": currency,
        "customers": customers,
    }
