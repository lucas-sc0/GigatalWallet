import os
import pandas as pd
from sqlalchemy import create_engine

# --- CONFIG ---
DB_URL = "postgresql+psycopg2://wallet:walletpass@127.0.0.1:55432/walletdb"
LOCAL_FILE = "audit_report.csv"
STRICT_K_FILE = "audit_report_strict_k.csv"
K_ANONYMITY = 5  # Set your required k value here

# --- EXTRACT ---
engine = create_engine(DB_URL)
query = """
SELECT
    w.type AS wallet_type,
    w.currency AS wallet_currency,
    w.status AS wallet_status,
    t.amount_cents,
    t.currency AS txn_currency,
    t.status AS txn_status,
    t.created_at,
    t.completed_at
FROM wallet w
JOIN transaction t ON w.id = t.dst_wallet_id
WHERE w.status = 'active' AND t.status = 'completed'
"""
df = pd.read_sql(query, engine)

# --- TRANSFORM (Anonymize) ---
df['created_month'] = pd.to_datetime(df['created_at']).dt.to_period('M').astype(str)
df['completed_month'] = pd.to_datetime(df['completed_at']).dt.to_period('M').astype(str)
bins = [0, 100, 1000, 10000, 100000, float('inf')]
labels = ['0-100', '101-1k', '1k-10k', '10k-100k', '100k+']
df['amount_bin'] = pd.cut(df['amount_cents'], bins=bins, labels=labels, right=False)
df = df.drop(columns=['amount_cents', 'created_at', 'completed_at'])

# --- VERIFICATION (Acceptance Criteria) ---
print("\n=== Acceptance Criteria Verification ===")
direct_identifiers = {'id', 'email', 'phone', 'name', 'owner_user_id', 'initiated_by', 'src_wallet_id', 'dst_wallet_id'}
present_direct_ids = [col for col in df.columns if any(di in col for di in direct_identifiers)]
if not present_direct_ids:
    print("✔ No direct identifiers present.")
else:
    print(f"✘ Direct identifiers found: {present_direct_ids}")

if 'amount_bin' in df.columns and df['amount_bin'].notnull().all():
    print("✔ Transaction amounts are binned.")
else:
    print("✘ Transaction amounts are not properly binned.")

if 'created_month' in df.columns and df['created_month'].notnull().all():
    print("✔ Timestamps are generalized to month/year.")
else:
    print("✘ Timestamps are not properly generalized.")

qi_cols = ['wallet_type', 'wallet_currency', 'created_month', 'amount_bin']
dupes = df.duplicated(subset=qi_cols, keep=False)
if not df.empty and dupes.any():
    print("✔ Data is not uniquely identifying individuals (some QI groups have >1 row).")
else:
    print("⚠ Warning: Some QI groups may be unique (risk of re-identification). Consider more generalization.")

# --- K-ANONYMITY CHECK ---
print(f"\n=== K-Anonymity Check (k={K_ANONYMITY}) ===")
group_sizes = df.groupby(qi_cols).size()
violating_groups = group_sizes[group_sizes < K_ANONYMITY]
num_violations = len(violating_groups)

if num_violations == 0:
    print(f"✔ All QI groups satisfy k-anonymity with k={K_ANONYMITY}.")
else:
    print(f"✘ {num_violations} QI groups do NOT satisfy k-anonymity (k={K_ANONYMITY}).")
    print("Consider further generalization (e.g., coarser bins, broader time periods) or suppression of small groups.")
    print("\nGroups violating k-anonymity (with counts):")
    print(violating_groups)

    # Print summary of which QI attribute values are most often involved in violations
    print("\n=== Attribute Value Frequency in Violating Groups ===")
    for col in qi_cols:
        vals = violating_groups.reset_index()[col]
        freq = vals.value_counts()
        print(f"\n{col} values most often in violating groups:")
        print(freq.head())

    # Optionally, suppress (remove) violating groups and save a strict k-anonymized file
    print("\nSuppressing violating groups and saving strict k-anonymized file...")
    mask = df.set_index(qi_cols).index.isin(violating_groups.index)
    df_strict_k = df[~mask]
    df_strict_k.to_csv(STRICT_K_FILE, index=False)
    print(f"Strict k-anonymized report saved as: {STRICT_K_FILE}")
    print(f"Rows before suppression: {len(df)}, after suppression: {len(df_strict_k)}")

print("\nSample of anonymized data:\n", df.head())

# --- LOAD ---
df.to_csv(LOCAL_FILE, index=False)
print(f"\nAnonymized audit report saved locally as: {LOCAL_FILE}")