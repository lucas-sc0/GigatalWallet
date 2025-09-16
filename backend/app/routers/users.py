from fastapi import APIRouter, Depends
from ..deps.auth import TokenUser, get_current_user

router = APIRouter(prefix="", tags=["users"])

@router.get("/me")
def me(user: TokenUser = Depends(get_current_user)):
    return {
        "sub": user.sub,
        "email": user.email,
        "roles": user.roles,
        "name": user.name,
        "given_name": user.given_name,
        "family_name": user.family_name,
        "preferred_username": user.preferred_username,
    }
