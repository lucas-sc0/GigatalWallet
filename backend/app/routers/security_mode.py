from dataclasses import asdict
from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..deps.auth import require_roles, TokenUser
from ..security_mode import security_mode


router = APIRouter(prefix="/security-mode", tags=["security"])


class SecurityModeOut(BaseModel):
    enabled: bool
    updated_at: datetime
    updated_by: str | None = None


class SecurityModeUpdate(BaseModel):
    enabled: bool


@router.get("", response_model=SecurityModeOut)
def read_security_mode(_: TokenUser = Depends(require_roles("customer", "merchant", "admin", "External Auditor"))):
    state = security_mode.get_state()
    return SecurityModeOut(**asdict(state))


@router.put("", response_model=SecurityModeOut)
def update_security_mode(
    payload: SecurityModeUpdate,
    user: TokenUser = Depends(require_roles("admin")),
):
    state = security_mode.set_enabled(payload.enabled, updated_by=user.sub)
    return SecurityModeOut(**asdict(state))
