import logging
from fastapi import Depends, HTTPException, status, Header
from typing import Optional
from pydantic import BaseModel, EmailStr
from ..security import verify_jwt
from ..settings import settings
import uuid
from ..db import SessionLocal, set_current_user
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

class TokenUser(BaseModel):
    sub: str
    email: Optional[EmailStr] = None
    roles: list[str] = []
    name: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    preferred_username: Optional[str] = None


def _extract_roles(claims: dict) -> list[str]:
    roles: set[str] = set()
    # realm_access.roles or resource_access.<client>.roles
    realm = claims.get("realm_access", {}).get("roles", [])
    roles.update(realm or [])
    resource_access = claims.get("resource_access", {})
    for v in resource_access.values():
        roles.update(v.get("roles", []) or [])

    # Normalize to recognized application roles while preserving a predictable priority
    priority = ("External Auditor", "admin", "merchant", "customer")
    normalized = [role for role in priority if role in roles]

    # Include any additional roles Keycloak might issue without blocking access decisions
    extras = sorted(r for r in roles if r not in normalized)
    return normalized + extras


def get_current_user(authorization: Optional[str] = Header(None)) -> TokenUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid Authorization header")
    token = authorization.split(" ", 1)[1]
    try:
        claims = verify_jwt(token)
    except Exception as e:
        logger.warning("Token verification failed: %s", e)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from e
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        # Derive a stable UUID from other identifiers if sub is missing
        ident = (
            claims.get("sub")
            or claims.get("sid")
            or claims.get("preferred_username")
            or claims.get("email")
        )
        if not ident:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims: missing sub")
        sub = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{settings.keycloak_issuer}:{ident}"))
    return TokenUser(
        sub=sub,
        email=claims.get("email"),
        roles=_extract_roles(claims),
        name=claims.get("name"),
        given_name=claims.get("given_name"),
        family_name=claims.get("family_name"),
        preferred_username=claims.get("preferred_username"),
    )


def get_db(user: TokenUser = Depends(get_current_user)) -> Session:
    db = SessionLocal()
    try:
        # Set session GUC for RLS
        set_current_user(db, user.sub)
        yield db
    finally:
        db.close()


def require_roles(*allowed: str):
    """FastAPI dependency to require at least one of the given roles."""
    def _dep(user: TokenUser = Depends(get_current_user)) -> TokenUser:
        for r in user.roles:
            if r in allowed:
                return user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient role. Requires one of: {', '.join(allowed)}",
        )
    return _dep
