-- Requires uuid-ossp (you already created it in 01-init.sql)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS tx (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  memo TEXT
);

CREATE TABLE IF NOT EXISTS ledger_entry (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  tx_id UUID NOT NULL REFERENCES tx(id) ON DELETE CASCADE,
  wallet_id UUID NOT NULL REFERENCES wallet(id) ON DELETE CASCADE,
  amount NUMERIC(18,2) NOT NULL, -- signed: + credit to wallet, - debit from wallet
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_ledger_wallet ON ledger_entry(wallet_id);
CREATE INDEX IF NOT EXISTS ix_ledger_tx ON ledger_entry(tx_id);

-- Handy view/function (optional)
CREATE OR REPLACE FUNCTION wallet_balance(p_wallet_id UUID)
RETURNS NUMERIC
LANGUAGE sql STABLE
AS $$
  SELECT COALESCE(SUM(amount), 0)::NUMERIC(18,2)
  FROM ledger_entry
  WHERE wallet_id = p_wallet_id
$$;
