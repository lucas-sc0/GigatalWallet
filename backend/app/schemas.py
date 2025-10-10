from pydantic import BaseModel, Field, EmailStr, condecimal
from pydantic.config import ConfigDict
from typing import Optional
from datetime import datetime
from uuid import UUID
from decimal import Decimal

class WalletOut(BaseModel):
    id: UUID
    owner_user_id: UUID
    type: str
    currency: str
    status: str | None = None
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)

class TxnCreate(BaseModel):
    src_wallet_id: UUID
    dst_wallet_id: UUID
    amount_cents: int = Field(gt=0)

class TxnOut(BaseModel):
    id: str
    status: str

class BalanceOut(BaseModel):
    wallet_id: UUID
    currency: str
    balance: Decimal

class SendRequest(BaseModel):
    from_wallet_id: str
    to_wallet_id: str
    amount: condecimal(gt=Decimal("0"), max_digits=18, decimal_places=2)
    currency: str
    memo: Optional[str] = None

class SendResponse(BaseModel):
    tx_id: UUID
    from_wallet_balance: Decimal
    to_wallet_balance: Decimal
    memo_html: Optional[str] = None

class AdminTopUpRequest(BaseModel):
    wallet_id: UUID
    currency: str
    amount: condecimal(gt=Decimal("0"), max_digits=18, decimal_places=2)
    reason: Optional[str] = Field(default=None, max_length=280)

class AdminTopUpResponse(BaseModel):
    tx_id: UUID
    wallet_id: UUID
    currency: str
    amount: Decimal
    new_balance: Decimal
    wallet_remaining: int
    admin_remaining: int


class TxnHistoryItem(BaseModel):
    id: UUID
    created_at: datetime
    amount_cents: int
    currency: str
    src_wallet_id: Optional[UUID] = None
    dst_wallet_id: Optional[UUID] = None
    src_wallet_label: Optional[str] = None
    dst_wallet_label: Optional[str] = None
    src_user_id: Optional[UUID] = None
    dst_user_id: Optional[UUID] = None
    src_email: Optional[EmailStr] = None
    dst_email: Optional[EmailStr] = None
    src_name: Optional[str] = None
    dst_name: Optional[str] = None
