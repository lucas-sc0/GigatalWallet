from functools import lru_cache
from typing import Any, Dict, Optional, Set
from urllib.parse import urlparse, urlunparse
import logging

import httpx
from jose import JWTError, jwt

from .security_mode import security_mode
from .settings import settings

logger = logging.getLogger(__name__)
_SECURE_ALGORITHMS = ["RS256", "RS384", "RS512", "ES256", "ES384", "ES512"]


def _build_allowed_issuers() -> Set[str]:
    allowed: Set[str] = set()
    base = settings.keycloak_issuer
    if base:
        allowed.add(base)

    raw_extra = settings.keycloak_allowed_issuers or ""
    for part in raw_extra.split(","):
        cleaned = part.strip()
        if cleaned:
            allowed.add(cleaned)

    parsed = urlparse(base)
    if parsed.scheme and parsed.hostname and parsed.hostname not in {"localhost", "127.0.0.1"}:
        alt_netloc = "localhost"
        if parsed.port:
            alt_netloc = f"localhost:{parsed.port}"
        alt = parsed._replace(netloc=alt_netloc)
        allowed.add(urlunparse(alt))

    return allowed


_ALLOWED_ISSUERS = _build_allowed_issuers()


def _audiences_from_claims(claims: Dict[str, Any]) -> Set[str]:
    aud = claims.get("aud")
    if isinstance(aud, str):
        return {aud}
    if isinstance(aud, (list, tuple, set)):
        return {str(value) for value in aud if isinstance(value, str)}
    return set()


def _resource_clients(claims: Dict[str, Any]) -> Set[str]:
    res = claims.get("resource_access")
    if isinstance(res, dict):
        return {str(key) for key in res.keys()}
    return set()


def _ensure_required_client(claims: Dict[str, Any]) -> None:
    raw_required = settings.keycloak_audience
    if not raw_required:
        return

    required_values = {part.strip() for part in raw_required.split(',') if part.strip()}
    if not required_values:
        return

    audiences = _audiences_from_claims(claims)
    azp = claims.get('azp')
    resources = _resource_clients(claims)

    for value in required_values:
        if value in audiences or value == azp or value in resources:
            return

    logger.warning(
        "Token rejected: required audience(s) %s not satisfied. aud=%s azp=%s resource_access=%s",
        sorted(required_values),
        audiences,
        azp,
        sorted(resources),
    )
    raise JWTError("Token missing required audience/client identifier")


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
    if not security_mode.is_enabled():
        # Deliberately skip signature verification so demo attacks can forge tokens when security mode is off.
        return jwt.get_unverified_claims(token)

    headers = jwt.get_unverified_header(token)
    kid = headers.get("kid")
    key = _jwk_for_kid(kid) if kid else None
    if not key:
        logger.warning("Rejecting token: signing key not found for kid=%s", kid)
        raise JWTError("Signing key not found for token kid")

    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=_SECURE_ALGORITHMS,
            options={
                "require_sub": False,
                "require_exp": True,
                "verify_aud": False,
                "require_aud": False,
                "verify_iss": False,
            },
        )
    except JWTError as exc:
        logger.warning("JWT signature/claims validation failed: %s", exc)
        raise

    issuer = claims.get("iss")
    if not isinstance(issuer, str):
        logger.warning("Token missing issuer claim: claims=%s", claims)
        raise JWTError("Token missing issuer claim")
    if _ALLOWED_ISSUERS and issuer not in _ALLOWED_ISSUERS:
        logger.warning("Token issuer %s not in allowed set %s", issuer, _ALLOWED_ISSUERS)
        raise JWTError("Token issuer not allowed")

    _ensure_required_client(claims)
    return claims

