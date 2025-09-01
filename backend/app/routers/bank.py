from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict

router = APIRouter(prefix="/api", tags=["bank"])


class AccountCreate(BaseModel):
    id: str = Field(..., min_length=1)
    balance: float = Field(..., ge=0)


class Account(BaseModel):
    id: str
    balance: float


class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: float = Field(..., gt=0)


# In-memory account store for tests/demo. Keep simple and resettable.
ACCOUNTS: Dict[str, float] = {}


@router.post("/accounts", status_code=201)
def create_account(payload: AccountCreate):
    if payload.id in ACCOUNTS:
        raise HTTPException(status_code=400, detail="account exists")
    ACCOUNTS[payload.id] = float(payload.balance)
    return {"id": payload.id, "balance": ACCOUNTS[payload.id]}


@router.get("/accounts/{account_id}")
def get_account(account_id: str):
    if account_id not in ACCOUNTS:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": account_id, "balance": ACCOUNTS[account_id]}


@router.post("/transfer")
def transfer(req: TransferRequest):
    if req.from_account not in ACCOUNTS or req.to_account not in ACCOUNTS:
        raise HTTPException(status_code=404, detail="account not found")
    if ACCOUNTS[req.from_account] < req.amount:
        raise HTTPException(status_code=400, detail="insufficient funds")
    ACCOUNTS[req.from_account] -= float(req.amount)
    ACCOUNTS[req.to_account] += float(req.amount)
    return {"status": "ok"}
