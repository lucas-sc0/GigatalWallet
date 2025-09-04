from typing import Dict, Any, Optional
from jose import jwt, JWTError
import httpx
from functools import lru_cache
from .settings import settings

@lru_cache(maxsize=1)
def _jwks() -> Dict[str, Any]:
    jwks_url = f"{settings.keycloak_issuer}/protocol/openid-connect/certs"
    r = httpx.get(jwks_url, timeout=10.0)
    r.raise_for_status()
    return r.json()

def _jwk_for_kid(kid: str) -> Optional[Dict[str, Any]]:
    for k in _jwks().get("keys", []):
        if k.get("kid") == kid:
            return k
    return None

def verify_jwt(token: str) -> Dict[str, Any]:
    try:
        headers = jwt.get_unverified_header(token)
        kid = headers.get("kid")
        key = _jwk_for_kid(kid) if kid else None
        if not key:
            raise JWTError("Signing key not found for token kid")

        # Dev-friendly: verify signature and audience, but skip strict issuer check.
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256", "RS384", "RS512"],
            audience=settings.keycloak_audience,            # keep aud check (set to "account")
            options={"verify_aud": True, "verify_iss": False},
            # issuer=settings.keycloak_issuer,             # <- omit to avoid localhost vs keycloak mismatch
        )
        return claims
    except JWTError as e:
        raise e
