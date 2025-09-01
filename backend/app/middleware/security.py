from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send
from fastapi import Request
import os


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next):
        """Add common security headers to every response.

        Notes:
        - HSTS is only added when the request scheme is https to avoid issues on localhost.
        - Cache-Control is set to no-store for dynamic API responses to avoid stale sensitive data.
        - Some warnings (Sec-Fetch-*) are browser-sent and cannot be set server-side.
        """
        response = await call_next(request)

        # Prevent clickjacking
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")

        # Prevent MIME-sniffing
        response.headers.setdefault("X-Content-Type-Options", "nosniff")

        # Basic Permissions-Policy (formerly Feature-Policy)
        # Restrict powerful features by default
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), microphone=(), camera=(), interest-cohort=()",
        )

        # Referrer policy
        response.headers.setdefault("Referrer-Policy", "no-referrer")

        # Content Security Policy - keep this conservative; adjust for your frontend needs.
        # NOTE: overly strict CSP may break legitimate frontend functionality; tailor in production.
        # Only relax CSP for the documentation pages when running locally or when the
        # DEV_REDOC_ALLOW environment variable is set. This minimizes risk by keeping
        # the relaxed policy scoped to `/redoc` and `/docs`.
        allow_docs = os.environ.get("DEV_REDOC_ALLOW", "").lower() in ("1", "true", "yes")
        is_local = request.url.hostname in ("localhost", "127.0.0.1")

        # relax for /redoc and /docs only - to be reviewed again
        is_docs_path = str(request.url.path).lstrip("/").startswith(("redoc", "docs"))

        if (allow_docs or is_local) and is_docs_path:
            # Allow the Redoc CDN, Google Fonts, CDN scripts/styles, and blob workers for dev only.
            # NOTE: This intentionally relaxes CSP for local documentation pages so 3rd-party
            # script/style/image/CDN assets and workers can function. Keep this scoped to
            # /redoc and /docs and to local/dev environments only.
            csp = (
                "default-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com https://fonts.gstatic.com https://fastapi.tiangolo.com https://cdn.redoc.ly;"
                "script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline';"
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net;"
                "font-src https://fonts.gstatic.com;"
                "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.redoc.ly;"
                "worker-src 'self' blob:;"
                "object-src 'none';"
            )
        else:
            csp = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none';"
        response.headers.setdefault("Content-Security-Policy", csp)

        # Cache control for API responses
        # For static assets you may want a different policy; this is aggressive for APIs.
        response.headers.setdefault(
            "Cache-Control", "no-store, no-cache, must-revalidate, proxy-revalidate, max-age=0"
        )

        # HSTS only for HTTPS requests
        try:
            scheme = request.url.scheme
        except Exception:
            scheme = "http"
        if scheme == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")

        return response
