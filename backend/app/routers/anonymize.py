# Testing anonymization with k-anonymity - to be further expanded as the app progress with more data fields to handle.
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
import pandas as pd

from ..deps.auth import get_db, require_roles, TokenUser

router = APIRouter(prefix="/api/anonymize", tags=["anonymize"])


@router.get("/report")
def anonymize_users_and_wallets(
    db: Session = Depends(get_db),
    _: TokenUser = Depends(require_roles("admin", "External Auditor")),
):
    k = 5 # set the threshold for k-anonymity at 5.
    # --- USERS ---
    user_query = text("SELECT id, email, phone, name, status, created_at FROM app_user")
    user_result = db.execute(user_query)
    user_df = pd.DataFrame(user_result.fetchall(), columns=user_result.keys())

    # Simple anonymization: mask email and phone
    user_df['email'] = user_df['email'].apply(lambda x: x[:2] + '***@***.com' if x else None)
    user_df['phone'] = user_df['phone'].apply(lambda x: '********' if x else None)

    # Enforce k-anonymity: only include groups with at least k records (grouped by 'status')
    user_grouped = user_df.groupby(['status']).filter(lambda x: len(x) >= k)

    # Save anonymized user data to CSV
    user_output_path = 'anonymized_users.csv'
    user_grouped.to_csv(user_output_path, index=False)

    # --- WALLETS ---
    wallet_query = text("SELECT id, owner_user_id, type, currency, status, created_at FROM wallet")
    wallet_result = db.execute(wallet_query)
    wallet_df = pd.DataFrame(wallet_result.fetchall(), columns=wallet_result.keys())

    # Mask owner_user_id (show only first 4 chars, rest as asterisks)
    wallet_df['owner_user_id'] = wallet_df['owner_user_id'].apply(
        lambda x: str(x)[:4] + '****' if x is not None else None
    )

    # Enforce k-anonymity: only include groups with at least k records (grouped by 'type', 'currency', 'status')
    wallet_grouped = wallet_df.groupby(['type', 'currency', 'status']).filter(lambda x: len(x) >= k)

    # Save anonymized wallet data to CSV
    wallet_output_path = 'anonymized_wallets.csv'
    wallet_grouped.to_csv(wallet_output_path, index=False)

    return {
        "message": "Anonymized data exported (k-anonymity)",
        "user_file": user_output_path,
        "user_rows": len(user_grouped),
        "wallet_file": wallet_output_path,
        "wallet_rows": len(wallet_grouped)
    }
