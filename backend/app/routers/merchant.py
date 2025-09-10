from fastapi import APIRouter, Depends
from ..deps.auth import require_roles, TokenUser

router = APIRouter(prefix="/merchant", tags=["merchant"])


@router.get("/ping")
def merchant_ping(user: TokenUser = Depends(require_roles("merchant"))):
    return {"ok": True, "role": "merchant", "sub": user.sub}

