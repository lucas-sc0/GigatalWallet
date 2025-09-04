
-- Enable extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;

-- Create custom namespace for app
CREATE SCHEMA IF NOT EXISTS public;

-- Custom GUC (no explicit creation needed; Postgres allows custom parameters)
-- We'll rely on current_setting('app.current_user_id', true)

-- Roles
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN
        CREATE ROLE app_role LOGIN PASSWORD 'app_password';
    END IF;
END$$;

-- App tables
CREATE TABLE IF NOT EXISTS app_user (
    id UUID PRIMARY KEY,
    email CITEXT UNIQUE,
    phone TEXT,
    name TEXT,
    status TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wallet (
    id UUID PRIMARY KEY,
    owner_user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
    type TEXT CHECK (type IN ('customer','merchant')),
    currency TEXT DEFAULT 'SGD',
    status TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS account (
    id UUID PRIMARY KEY,
    wallet_id UUID REFERENCES wallet(id) ON DELETE CASCADE,
    type TEXT CHECK (type IN ('cash')),
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS transaction (
    id UUID PRIMARY KEY,
    src_wallet_id UUID REFERENCES wallet(id),
    dst_wallet_id UUID REFERENCES wallet(id),
    amount_cents BIGINT CHECK (amount_cents > 0),
    currency TEXT,
    status TEXT CHECK (status IN ('pending','completed','failed')),
    initiated_by UUID REFERENCES app_user(id),
    created_at TIMESTAMPTZ DEFAULT now(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ledger_entry (
    id UUID PRIMARY KEY,
    txn_id UUID REFERENCES transaction(id) ON DELETE CASCADE,
    account_id UUID REFERENCES account(id) ON DELETE CASCADE,
    amount_cents BIGINT NOT NULL,
    direction TEXT CHECK (direction IN ('debit','credit')),
    created_at TIMESTAMPTZ DEFAULT now()
);

-- RLS
ALTER TABLE wallet ENABLE ROW LEVEL SECURITY;
ALTER TABLE account ENABLE ROW LEVEL SECURITY;
ALTER TABLE transaction ENABLE ROW LEVEL SECURITY;

-- Policy: wallet rows visible only to owner
DROP POLICY IF EXISTS wallet_owner_isolation ON wallet;
CREATE POLICY wallet_owner_isolation ON wallet
    USING (owner_user_id::text = current_setting('app.current_user_id', true));

-- Policy: account rows only if wallet belongs to current user
DROP POLICY IF EXISTS account_wallet_owner_isolation ON account;
CREATE POLICY account_wallet_owner_isolation ON account
    USING (
        wallet_id IN (SELECT w.id FROM wallet w WHERE w.owner_user_id::text = current_setting('app.current_user_id', true))
    );

-- Policy: transactions visible if user owns src or dst wallet
DROP POLICY IF EXISTS txn_visibility ON transaction;
CREATE POLICY txn_visibility ON transaction
    USING (
        src_wallet_id IN (SELECT id FROM wallet WHERE owner_user_id::text = current_setting('app.current_user_id', true))
        OR
        dst_wallet_id IN (SELECT id FROM wallet WHERE owner_user_id::text = current_setting('app.current_user_id', true))
    );

-- Grant minimal rights to app_role
GRANT CONNECT ON DATABASE walletdb TO app_role;
GRANT USAGE ON SCHEMA public TO app_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_role;

-- Helper function to upsert user + default wallet/account
CREATE OR REPLACE FUNCTION ensure_user_and_wallet(p_user_id UUID, p_email TEXT)
RETURNS VOID AS $$
DECLARE
    wid UUID;
    aid UUID;
BEGIN
    -- user
    INSERT INTO app_user(id, email, status) VALUES (p_user_id, p_email, 'active')
    ON CONFLICT (id) DO UPDATE SET email = EXCLUDED.email;

    -- wallet
    SELECT id INTO wid FROM wallet WHERE owner_user_id = p_user_id LIMIT 1;
    IF wid IS NULL THEN
        wid := gen_random_uuid();
        INSERT INTO wallet(id, owner_user_id, type, currency, status) VALUES (wid, p_user_id, 'customer', 'SGD', 'active');
        aid := gen_random_uuid();
        INSERT INTO account(id, wallet_id, type) VALUES (aid, wid, 'cash');
    END IF;
END;
$$ LANGUAGE plpgsql;
