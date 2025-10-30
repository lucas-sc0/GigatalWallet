from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from uuid import UUID as UUID_t

from ..deps.auth import get_db, TokenUser, get_current_user
from .. import models, schemas
from ..security_mode import security_mode

_UNABLE_DETAIL = "Unable to resolve recipient. Confirm the identifier with the counterparty."


def _mask_email(email: str | None) -> str | None:
    if not email:
        return None
    local, _, domain = email.partition("@")
    local = local.strip()
    if not local:
        masked_local = "***"
    elif len(local) == 1:
        masked_local = f"{local[0]}*"
    elif len(local) == 2:
        masked_local = f"{local[0]}*"
    else:
        masked_local = f"{local[0]}{'*' * (len(local) - 2)}{local[-1]}"
    domain = domain.strip()
    if not domain:
        return masked_local
    return f"{masked_local}@{domain}"


def _mask_alias(alias: str | None) -> str | None:
    if not alias:
        return None
    parts = alias.split()
    masked_parts: list[str] = []
    for part in parts:
        token = part.strip()
        if not token:
            continue
        if len(token) == 1:
            masked_parts.append(f"{token}*")
        elif len(token) == 2:
            masked_parts.append(f"{token[0]}*")
        else:
            masked_parts.append(f"{token[0]}{'*' * (len(token) - 2)}{token[-1]}")
    return " ".join(masked_parts) if masked_parts else None

router = APIRouter(prefix="/wallets", tags=["wallets"])

@router.get("", response_model=list[schemas.WalletOut])
def list_my_wallets(
    db: Session = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    owner_uuid = UUID_t(user.sub)  # <-- parse once
    rows = (
        db.query(models.Wallet)
          .filter(models.Wallet.owner_user_id == owner_uuid)
          .all()
    )
    return rows


@router.post("/resolve", response_model=schemas.WalletResolveResponse)
def resolve_wallet_identifier(
    payload: schemas.WalletResolveRequest,
    db: Session = Depends(get_db),
    _: TokenUser = Depends(get_current_user),
):
    secure_mode = security_mode.is_enabled()

    identifier = (payload.identifier or "").strip()
    currency = (payload.currency or "").strip().upper()

    if not identifier or not currency:
        raise HTTPException(status_code=400, detail=_UNABLE_DETAIL)

    def unresolved():
        raise HTTPException(status_code=400, detail=_UNABLE_DETAIL)

    match_row: dict | None = None
    match_type: str = "wallet_id"

    if secure_mode:
        identifier_uuid: str | None = None
        try:
            identifier_uuid = str(UUID_t(identifier))
        except ValueError:
            identifier_uuid = None

        if identifier_uuid:
            match_row = db.execute(
                text(
                    """
                    SELECT w.id, w.currency, u.email, u.name
                    FROM wallet w
                    JOIN app_user u ON u.id = w.owner_user_id
                    WHERE w.id = :wid
                    """
                ),
                {"wid": identifier_uuid},
            ).mappings().first()
            if not match_row or str(match_row["currency"]).upper() != currency:
                unresolved()
            match_type = "wallet_id"
        elif "@" in identifier:
            match_row = db.execute(
                text(
                    """
                    SELECT w.id, w.currency, u.email, u.name
                    FROM app_user u
                    JOIN wallet w ON w.owner_user_id = u.id
                    WHERE u.email = :identifier AND w.currency = :currency
                    LIMIT 1
                    """
                ),
                {"identifier": identifier, "currency": currency},
            ).mappings().first()
            if not match_row:
                unresolved()
            match_type = "email"
        else:
            matches = db.execute(
                text(
                    """
                    SELECT w.id, w.currency, u.email, u.name
                    FROM app_user u
                    JOIN wallet w ON w.owner_user_id = u.id
                    WHERE lower(u.name) = lower(:alias)
                      AND w.currency = :currency
                    """
                ),
                {"alias": identifier, "currency": currency},
            ).mappings().all()
            if not matches or len(matches) > 1:
                unresolved()
            match_row = matches[0]
            match_type = "alias"
    else:
        # SECURITY DEMO: In insecure/demo mode we allow broad matching for
        # educational purposes but use parameterized SQL placeholders instead
        # of inline string interpolation to avoid flagged injection patterns.
        query = text(
            """
            SELECT w.id, w.currency, u.email, u.name
            FROM app_user u
            JOIN wallet w ON w.owner_user_id = u.id
            WHERE w.currency = :currency
              AND (
                    w.id::text = :identifier_exact
                 OR lower(u.email) LIKE lower(:email_like)
                 OR lower(u.name) LIKE lower(:name_like)
              )
            LIMIT 1
            """
        )
        match_row = db.execute(
            query,
            {
                "currency": currency,
                "identifier_exact": identifier,
                "email_like": f"%{identifier}%",
                "name_like": f"%{identifier}%",
            },
        ).mappings().first()
        if not match_row:
            unresolved()
        try:
            UUID_t(identifier)
            match_type = "wallet_id"
        except ValueError:
            match_type = "email" if "@" in identifier else "alias"

    row_data = dict(match_row)

    return {
        "wallet_id": row_data["id"],
        "currency": row_data["currency"],
        "match_type": match_type,
        "owner_email_masked": _mask_email(row_data.get("email")),
        "owner_alias_masked": _mask_alias(row_data.get("name")),
    }


@router.get("/{wallet_id}/balance", response_model=schemas.BalanceOut)
def get_wallet_balance(
    wallet_id: UUID_t,
    db: Session = Depends(get_db),
    user: TokenUser = Depends(get_current_user),
):
    w = db.get(models.Wallet, wallet_id)
    if not w or w.owner_user_id != UUID_t(user.sub):
        raise HTTPException(status_code=404, detail="Wallet not found")

    cents = db.execute(
        text("SELECT wallet_balance(:wid)"),
        {"wid": str(wallet_id)},
    ).scalar() or 0
    # Return decimal currency value
    from decimal import Decimal
    return {"wallet_id": wallet_id, "currency": w.currency, "balance": Decimal(cents) / Decimal(100)}
