from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID as UUID_t
import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..deps.auth import get_db, TokenUser, require_roles
from ..settings import settings
from .. import schemas
from ..security_mode import security_mode

router = APIRouter(prefix="/top-ups", tags=["top-ups"])


def _limits_payload() -> dict[str, int]:
    return {
        "max_amount_cents": settings.admin_topup_max_amount_cents,
        "wallet_daily_limit": settings.admin_topup_wallet_daily_limit,
        "user_daily_limit": settings.admin_topup_admin_daily_limit,
    }


@router.get("/limits")
def get_topup_limits(
    user: TokenUser = Depends(require_roles("customer", "merchant", "admin", "External Auditor")),
):
    return _limits_payload()


def _clean_db_error(error: Exception | str, default: str = "Top-up failed") -> str:
    if isinstance(error, Exception):
        orig = getattr(error, "orig", None)
        diag = getattr(orig, "diag", None) if orig is not None else None
        if diag is not None and getattr(diag, "message_primary", None):
            cleaned = diag.message_primary or ""
        elif orig is not None:
            cleaned = str(orig) or ""
        else:
            cleaned = str(error) or ""
    else:
        cleaned = error or ""

    cleaned = cleaned.strip()
    cleaned = cleaned.replace("psycopg.errors.RaiseException:", "")
    cleaned = cleaned.replace("psycopg2.errors.RaiseException:", "")
    cleaned = re.sub(r"\(psycopg(?:2)?\.errors\.[A-Za-z_]+\)\s*", "", cleaned)
    if cleaned.startswith("(") and ")" in cleaned:
        cleaned = cleaned.split(")", 1)[1]
    for token in ("DETAIL:", "CONTEXT:", "[SQL:", "(Background"):
        if token in cleaned:
            cleaned = cleaned.split(token, 1)[0]
    cleaned = cleaned.strip()
    return cleaned or default

@router.post("", response_model=schemas.TopUpResponse)
def create_top_up(
    payload: schemas.TopUpRequest,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("customer", "merchant", "admin", "External Auditor")),
):
    secure_mode = security_mode.is_enabled()

    try:
        wallet_id = str(UUID_t(str(payload.wallet_id).strip()))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Wallet identifier must be a valid UUID") from exc

    wallet = db.execute(
        text("SELECT id, owner_user_id, currency FROM wallet WHERE id = :id"),
        {"id": wallet_id},
    ).mappings().first()

    if not wallet or str(wallet["owner_user_id"]) != user.sub:
        raise HTTPException(status_code=404, detail="Wallet not found")

    wallet_currency = str(wallet["currency"] or "").upper()
    requested_currency = (payload.currency or "").strip().upper()
    if not requested_currency:
        requested_currency = wallet_currency

    if secure_mode and requested_currency != wallet_currency:
        raise HTTPException(status_code=400, detail="Currency mismatch")

    amount = Decimal(str(payload.amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amount_cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if amount_cents <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    if amount_cents > settings.admin_topup_max_amount_cents:
        max_amount = Decimal(settings.admin_topup_max_amount_cents) / Decimal(100)
        raise HTTPException(status_code=400, detail=f"Amount exceeds maximum allowed top-up of {max_amount}")

    reason = payload.reason.strip() if payload.reason else None
    if reason == "":
        reason = None

    try:
        row = db.execute(
            text(
                "SELECT tx_id, new_balance_cents, wallet_remaining, admin_remaining "
                "FROM admin_top_up_wallet(:wallet_id, :amount_cents, :currency, :actor_id, :reason, :max_amount, :wallet_limit, :actor_limit)"
            ),
            {
                "wallet_id": wallet_id,
                "amount_cents": amount_cents,
                "currency": wallet_currency,
                "actor_id": user.sub,
                "reason": reason,
                "max_amount": settings.admin_topup_max_amount_cents,
                "wallet_limit": settings.admin_topup_wallet_daily_limit,
                "actor_limit": settings.admin_topup_admin_daily_limit,
            },
        ).mappings().first()
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        sanitized = _clean_db_error(exc)
        if secure_mode and "daily top-up limit" in sanitized.lower():
            raise HTTPException(status_code=400, detail=sanitized) from exc
        if secure_mode and "amount exceeds configured maximum" in sanitized.lower():
            raise HTTPException(status_code=400, detail="Amount exceeds maximum allowed top-up") from exc
        raise HTTPException(status_code=400, detail=sanitized) from exc

    if not row:
        raise HTTPException(status_code=500, detail="Top-up failed unexpectedly")

    return schemas.TopUpResponse(
        tx_id=row["tx_id"],
        wallet_id=UUID_t(wallet_id),
        currency=wallet_currency,
        amount=amount,
        new_balance=Decimal(row["new_balance_cents"]) / Decimal(100),
        wallet_remaining=int(row["wallet_remaining"]),
        admin_remaining=int(row["admin_remaining"]),
    )
