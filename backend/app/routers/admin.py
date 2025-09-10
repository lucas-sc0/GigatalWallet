from fastapi import APIRouter, Depends
from ..deps.auth import require_roles, TokenUser

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/ping")
def admin_ping(user: TokenUser = Depends(require_roles("admin"))):
    return {"ok": True, "role": "admin", "sub": user.sub}

