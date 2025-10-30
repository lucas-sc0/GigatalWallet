from sqlalchemy.exc import SQLAlchemyError
from html import escape
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from uuid import UUID as UUID_t

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..deps.auth import get_db, TokenUser, require_roles
from .. import schemas
from ..schemas import SendRequest, SendResponse
from ..security_mode import security_mode

router = APIRouter()


@router.get("/transactions", response_model=list[schemas.TxnHistoryItem])
def list_my_transactions(
    limit: int = 50,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("customer", "merchant", "admin", "External Auditor")),
):
    rows = db.execute(
        text("SELECT * FROM user_txn_history(:uid, :lim)"),
        {"uid": user.sub, "lim": max(1, min(limit, 200))},
    ).mappings().all()
    # RLS may hide the counterparty wallet -> names/emails may be null; that's expected.
    return [dict(r) for r in rows]


@router.post("/transactions", response_model=SendResponse)
def create_transaction(
    payload: SendRequest,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(require_roles("customer")),
):
    secure_mode = security_mode.is_enabled()

    raw_from_id = str(payload.from_wallet_id).strip()
    raw_to_id = str(payload.to_wallet_id).strip()

    if secure_mode:
        try:
            from_wallet_id = str(UUID_t(raw_from_id))
            to_wallet_id = str(UUID_t(raw_to_id))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Wallet identifiers must be valid UUIDs") from exc
    else:
        # In insecure mode we keep the raw identifiers to demonstrate SQL injection in downstream queries.
        from_wallet_id = raw_from_id
        to_wallet_id = raw_to_id

    if secure_mode:
        src = db.execute(
            text("SELECT id, owner_user_id, currency FROM wallet WHERE id = :id"),
            {"id": from_wallet_id},
        ).mappings().first()
    else:
        # SECURITY DEMO: In insecure/demo mode we accept raw identifiers but use
        # parameterized SQL (placeholders) to avoid accidental SQL injection patterns
        # while preserving the demo semantics (non-validated identifiers).
        unsafe_src_sql = "SELECT id, owner_user_id, currency FROM wallet WHERE id::text = :id_text"
        try:
            src = db.execute(text(unsafe_src_sql), {"id_text": from_wallet_id}).mappings().first()
        except SQLAlchemyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not src or str(src["owner_user_id"]) != str(UUID_t(user.sub)):
        raise HTTPException(status_code=404, detail="Source wallet not found")

    if secure_mode:
        dst = db.execute(
            text("SELECT id, currency FROM wallet WHERE id = :id"),
            {"id": to_wallet_id},
        ).mappings().first()
    else:
        # SECURITY DEMO: In insecure/demo mode we accept raw identifiers but use
        # parameterized SQL (placeholders) to avoid accidental SQL injection patterns
        # while preserving the demo semantics (non-validated identifiers).
        unsafe_dst_sql = "SELECT id, currency FROM wallet WHERE id::text = :id_text"
        try:
            dst = db.execute(text(unsafe_dst_sql), {"id_text": to_wallet_id}).mappings().first()
        except SQLAlchemyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not dst:
        raise HTTPException(status_code=404, detail="Destination wallet not found")

    resolved_dst_id = str(dst["id"])

    if secure_mode:
        if src["currency"] != payload.currency or dst["currency"] != payload.currency:
            raise HTTPException(status_code=400, detail="Currency mismatch")
        if str(src["id"]) == resolved_dst_id:
            raise HTTPException(status_code=400, detail="Cannot send to the same wallet")

    try:
        amount = Decimal(str(payload.amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise HTTPException(status_code=400, detail="Amount is too large.") from exc
    amount_cents = int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if amount_cents <= 0:
        raise HTTPException(status_code=400, detail="Amount must be > 0")

    if secure_mode:
        src_balance_before = db.execute(
            text("SELECT wallet_balance(:wid)"),
            {"wid": str(src["id"])},
        ).scalar() or 0
        if src_balance_before < amount_cents:
            raise HTTPException(status_code=400, detail="Insufficient funds to send")

    try:
        tx_id = db.execute(
            text("SELECT send_between_wallets(:src, :dst, :cents, :cur, :by)"),
            {
                "src": str(src["id"]),
                "dst": resolved_dst_id,
                "cents": amount_cents,
                "cur": payload.currency,
                "by": str(UUID_t(user.sub)),
            },
        ).scalar()
        db.commit()
    except Exception as e:
        db.rollback()
        msg = str(e)
        if secure_mode and "insufficient funds" in msg.lower():
            raise HTTPException(status_code=400, detail="Insufficient funds to send") from e
        raise HTTPException(status_code=400, detail=msg)

    from_cents = db.execute(
        text("SELECT wallet_balance(:wid)"),
        {"wid": str(src["id"])},
    ).scalar() or 0
    to_cents = db.execute(
        text("SELECT wallet_balance(:wid)"),
        {"wid": resolved_dst_id},
    ).scalar() or 0

    memo_html = None
    if payload.memo:
        memo_html = escape(payload.memo) if secure_mode else payload.memo

    return {
        "tx_id": tx_id,
        "from_wallet_balance": Decimal(from_cents) / Decimal(100),
        "to_wallet_balance": Decimal(to_cents) / Decimal(100),
        "memo_html": memo_html,
    }



