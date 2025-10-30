import logging
import os
from fastapi import FastAPI, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse

# Routers (keep demos/bank/anonymize temporarily for testing)
from .routers import health, user, wallet, demos, bank, anonymize
from .routers import users, wallets, transactions, bootstrap
from .routers import security_mode as security_mode_router
from .routers import admin as admin_router
from .routers import merchant as merchant_router
from .routers import topups as topups_router

# security middleware
from .middleware.security import SecurityHeadersMiddleware
from .dependencies import rls_context_dependency


# Control whether docs/openapi are exposed (disable in CI/production by default)
enable_docs = os.getenv("DEV_DOCS_ALLOW", "").lower() in ("1", "true", "yes")
app = FastAPI(
    title="Digital Wallet API",
    dependencies=[Depends(rls_context_dependency)],
    docs_url="/docs" if enable_docs else None,
    redoc_url="/redoc" if enable_docs else None,
    openapi_url="/openapi.json" if enable_docs else None,
)

# Configure basic logging
logging.basicConfig(level=logging.INFO)


# Generic exception handler to avoid leaking stack traces/details to clients.
@app.exception_handler(Exception)
async def internal_exception_handler(request: Request, exc: Exception):
    # Log full exception/server-side details but return a generic message to clients
    logging.exception("Unhandled exception while processing request %s %s: %s", request.method, request.url, exc)
    return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})

# Add security headers middleware early so all responses include headers
app.add_middleware(SecurityHeadersMiddleware)

# RLS context dependency is applied globally above

# Allow frontend (React dev server)
origins = [
    "http://localhost:5173",
    "http://localhost:8081",
    # After container resets, browsers sometimes resolve to 127.0.0.1
    "http://127.0.0.1:5173",
    "http://127.0.0.1:8081",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(health.router)
app.include_router(user.router)
app.include_router(wallet.router)
app.include_router(demos.router)
app.include_router(bank.router)  # to be removed after test
app.include_router(anonymize.router)  # Testing Anonymization
app.include_router(users.router)
app.include_router(wallets.router)
app.include_router(transactions.router)
app.include_router(bootstrap.router)
app.include_router(security_mode_router.router)
app.include_router(admin_router.router)
app.include_router(topups_router.router)
app.include_router(merchant_router.router)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    path = request.url.path or ""
    if (
        path.startswith("/top-ups")
        or path.startswith("/admin/top-ups")
        or (path.startswith("/transactions") and request.method.upper() == "POST")
    ):
        messages: list[str] = []
        for err in exc.errors():
            err_type = err.get("type", "")
            if err_type in {"decimal_max_digits", "decimal_whole_digits"}:
                messages.append("Amount is too large.")
            elif err_type == "decimal_max_places":
                messages.append("Amount must have at most two decimal places.")
            elif err_type == "decimal_gt":
                messages.append("Amount must be greater than zero.")
            else:
                msg = err.get("msg") or "Invalid input."
                messages.append(msg)
        simplified: list[str] = []
        for msg in messages or ["Invalid request."]:
            if msg not in simplified:
                simplified.append(msg)
        detail: str | list[str]
        if len(simplified) == 1:
            detail = simplified[0]
        else:
            detail = simplified
        return JSONResponse(status_code=400, content={"detail": detail})
    return await request_validation_exception_handler(request, exc)

@app.get("/")
def root():
    """Return a small welcome body so scanners don't 404 the site root."""
    return {"message": "Digital Wallet API"}


@app.get("/api")
def api_index():
    return {"api": "available"}


# respond to common crawler/static file requests to avoid 404 noise during scans
@app.get('/favicon.ico')
def favicon():
    # no content; return 204 so scanners assume no icon but it's not a 404
    from fastapi.responses import Response
    return Response(status_code=204)


@app.get('/robots.txt')
def robots_txt():
    from fastapi.responses import PlainTextResponse
    # disallow nothing by default; adjust for production
    return PlainTextResponse("User-agent: *\nDisallow:")


@app.get('/sitemap.xml')
def sitemap_xml():
    from fastapi.responses import PlainTextResponse
    # minimal sitemap; scanners only need a 200 to avoid 404
    return PlainTextResponse("<?xml version=\"1.0\" encoding=\"UTF-8\"?><urlset></urlset>", media_type='application/xml')

