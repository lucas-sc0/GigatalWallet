from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send
from fastapi import Request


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
