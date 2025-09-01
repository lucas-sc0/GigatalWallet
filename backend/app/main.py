from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import health, user, wallet



app = FastAPI(title="Digital Wallet API")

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
app.include_router(user.router)
app.include_router(wallet.router)