from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import health
from .routers import demos

# security middleware
from .middleware.security import SecurityHeadersMiddleware


app = FastAPI(title="Digital Wallet API")

# Add security headers middleware early so all responses include headers
app.add_middleware(SecurityHeadersMiddleware)

# Allow frontend (React dev server)
origins = ["http://localhost:5173"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(health.router)
app.include_router(demos.router)


@app.get("/")
def root():
    """Return a small welcome body so scanners don't 404 the site root."""
    return {"message": "Digital Wallet API"}


@app.get("/api")
def api_index():
    return {"api": "available"}
