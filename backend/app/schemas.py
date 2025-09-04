from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from uuid import UUID

class WalletOut(BaseModel):
    id: UUID
    owner_user_id: UUID
    type: str
    currency: str
    status: str | None = None
    created_at: datetime | None = None

    class Config:
        orm_mode = True

class TxnCreate(BaseModel):
    src_wallet_id: str
    dst_wallet_id: str
    amount_cents: int = Field(gt=0)

class TxnOut(BaseModel):
    id: str
    status: str
