from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from ..deps.auth import require_roles, TokenUser, get_db
from .. import schemas
from ..settings import settings

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/ping")
def admin_ping(user: TokenUser = Depends(require_roles("admin", "External Auditor"))):
    return {"ok": True, "roles": user.roles, "sub": user.sub}


@router.get("/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("admin", "External Auditor")),
):
    rows = db.execute(
        text("SELECT * FROM admin_wallets_overview(:lim)"),
        {"lim": 100000},
    ).mappings().all()
    wallets = [dict(r) for r in rows]

    # Role counts from persisted roles (set during /bootstrap)
    role_counts = db.execute(
        text(
            "SELECT role, COUNT(DISTINCT user_id) AS ct FROM app_user_role WHERE role IN ('customer','merchant','admin','External Auditor') GROUP BY role"
        )
    ).mappings().all()
    counts = {r["role"]: int(r["ct"]) for r in role_counts}

    is_external_auditor = "External Auditor" in user.roles
    for wallet in wallets:
        if is_external_auditor:
            wallet["sensitive_redacted"] = False
        else:
            wallet["balance_cents"] = None
            wallet["sensitive_redacted"] = True

    return {
        "total_customers": counts.get("customer", 0),
        "total_merchants": counts.get("merchant", 0),
        "total_admins": counts.get("admin", 0),
        "total_external_auditors": counts.get("External Auditor", 0),
        "wallets": wallets,
        "topup_limits": {
            "max_amount_cents": settings.admin_topup_max_amount_cents,
            "wallet_daily_limit": settings.admin_topup_wallet_daily_limit,
            "admin_daily_limit": settings.admin_topup_admin_daily_limit,
        },
    }


@router.post("/top-ups", response_model=schemas.AdminTopUpResponse)
def admin_top_up_wallet(
    payload: schemas.AdminTopUpRequest,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("admin")),
):
    amount = Decimal(payload.amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amount_cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))

    if amount_cents <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    if amount_cents > settings.admin_topup_max_amount_cents:
        max_amount = Decimal(settings.admin_topup_max_amount_cents) / Decimal(100)
        raise HTTPException(status_code=400, detail=f"Amount exceeds maximum allowed top-up of {max_amount}")

    currency = payload.currency.strip().upper()
    if not currency:
        raise HTTPException(status_code=400, detail="Currency is required")
    if len(currency) < 3 or len(currency) > 8:
        raise HTTPException(status_code=400, detail="Currency code length looks invalid")
    reason = payload.reason.strip() if payload.reason else None
    if reason == "":
        reason = None

    try:
        row = db.execute(
            text(
                "SELECT tx_id, new_balance_cents, wallet_remaining, admin_remaining "
                "FROM admin_top_up_wallet(:wallet_id, :amount_cents, :currency, :admin_id, :reason, :max_amount, :wallet_limit, :admin_limit)"
            ),
            {
                "wallet_id": str(payload.wallet_id),
                "amount_cents": amount_cents,
                "currency": currency,
                "admin_id": user.sub,
                "reason": reason,
                "max_amount": settings.admin_topup_max_amount_cents,
                "wallet_limit": settings.admin_topup_wallet_daily_limit,
                "admin_limit": settings.admin_topup_admin_daily_limit,
            },
        ).mappings().first()
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:  # surface database constraint/validation errors
        db.rollback()
        detail = str(exc)
        if "amount exceeds configured maximum" in detail:
            raise HTTPException(status_code=400, detail="Amount exceeds configured maximum") from exc
        sanitized = detail.replace("psycopg.errors.RaiseException:", "")
        sanitized = sanitized.replace("psycopg2.errors.RaiseException:", "")
        sanitized = sanitized.split("\n")[0].strip()
        sanitized = sanitized.split("DETAIL:", 1)[0].strip()
        sanitized = sanitized or "Top-up failed"
        raise HTTPException(status_code=400, detail=sanitized) from exc

    if not row:
        raise HTTPException(status_code=500, detail="Top-up failed unexpectedly")

    return schemas.AdminTopUpResponse(
        tx_id=row["tx_id"],
        wallet_id=payload.wallet_id,
        currency=currency,
        amount=amount,
        new_balance=Decimal(row["new_balance_cents"]) / Decimal(100),
        wallet_remaining=int(row["wallet_remaining"]),
        admin_remaining=int(row["admin_remaining"]),
    )
