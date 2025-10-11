-- =========
-- Extensions
-- =========
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;

-- =========
-- Schema
-- =========
-- Using the default public schema
CREATE SCHEMA IF NOT EXISTS public;

-- =========
-- Roles
-- =========
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN
    CREATE ROLE app_role LOGIN PASSWORD 'app_password';
  END IF;
END$$;

-- =========
-- Tables
-- =========
CREATE TABLE IF NOT EXISTS app_user (
  id         UUID PRIMARY KEY,
  email      CITEXT UNIQUE,
  phone      TEXT,
  name       TEXT,
  status     TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wallet (
  id            UUID PRIMARY KEY,
  owner_user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  type          TEXT CHECK (type IN ('customer','merchant','admin','External Auditor')),
  currency      TEXT DEFAULT 'SGD',
  status        TEXT,
  created_at    TIMESTAMPTZ DEFAULT now()
);

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'wallet_type_check'
      AND conrelid = 'wallet'::regclass
  ) THEN
    ALTER TABLE wallet DROP CONSTRAINT wallet_type_check;
  END IF;
  ALTER TABLE wallet
    ADD CONSTRAINT wallet_type_check CHECK (type IN ('customer','merchant','admin','External Auditor'));
END$$;

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'uq_wallet_owner_type'
      AND conrelid = 'wallet'::regclass
  ) THEN
    ALTER TABLE wallet DROP CONSTRAINT uq_wallet_owner_type;
  END IF;
END$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'uq_wallet_owner_type_currency'
      AND conrelid = 'wallet'::regclass
  ) THEN
    ALTER TABLE wallet
      ADD CONSTRAINT uq_wallet_owner_type_currency UNIQUE (owner_user_id, type, currency);
  END IF;
END$$;

-- Map Keycloak roles to users for admin analytics
CREATE TABLE IF NOT EXISTS app_user_role (
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  role    TEXT NOT NULL CHECK (role IN ('customer','merchant','admin','External Auditor')),
  created_at TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY (user_id, role)
);

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'app_user_role_role_check'
      AND conrelid = 'app_user_role'::regclass
  ) THEN
    ALTER TABLE app_user_role DROP CONSTRAINT app_user_role_role_check;
  END IF;
  ALTER TABLE app_user_role
    ADD CONSTRAINT app_user_role_role_check CHECK (role IN ('customer','merchant','admin','External Auditor'));
END$$;

CREATE TABLE IF NOT EXISTS account (
  id         UUID PRIMARY KEY,
  wallet_id  UUID REFERENCES wallet(id) ON DELETE CASCADE,
  type       TEXT CHECK (type IN ('cash')),
  created_at TIMESTAMPTZ DEFAULT now()
);

-- NOTE: "transaction" is a SQL keyword, but allowed as an identifier in Postgres.
-- Keep unquoted for simplicity; we won't create functions named "transaction".
CREATE TABLE IF NOT EXISTS transaction (
  id             UUID PRIMARY KEY,
  src_wallet_id  UUID REFERENCES wallet(id),
  dst_wallet_id  UUID REFERENCES wallet(id),
  amount_cents   BIGINT CHECK (amount_cents > 0),
  currency       TEXT,
  status         TEXT CHECK (status IN ('pending','completed','failed')),
  initiated_by   UUID REFERENCES app_user(id),
  created_at     TIMESTAMPTZ DEFAULT now(),
  completed_at   TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ledger_entry (
  id           UUID PRIMARY KEY,
  txn_id       UUID REFERENCES transaction(id) ON DELETE CASCADE,
  account_id   UUID REFERENCES account(id) ON DELETE CASCADE,
  amount_cents BIGINT NOT NULL,
  direction    TEXT CHECK (direction IN ('debit','credit')), -- debit reduces cash; credit increases cash
  created_at   TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS admin_topup_audit (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  admin_user_id UUID REFERENCES app_user(id) ON DELETE RESTRICT,
  wallet_id UUID REFERENCES wallet(id) ON DELETE CASCADE,
  amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
  currency TEXT NOT NULL,
  reason TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- =========
-- Defaults for UUID primary keys (safe to run repeatedly)
-- =========
ALTER TABLE app_user     ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE wallet       ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE account      ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE transaction  ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE ledger_entry ALTER COLUMN id SET DEFAULT gen_random_uuid();
ALTER TABLE admin_topup_audit ALTER COLUMN id SET DEFAULT gen_random_uuid();

-- =========
-- Useful constraints / indexes
-- =========
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'account_wallet_type_unique'
  ) THEN
    ALTER TABLE account ADD CONSTRAINT account_wallet_type_unique UNIQUE (wallet_id, type);
  END IF;
END$$;

CREATE INDEX IF NOT EXISTS idx_account_wallet_id          ON account(wallet_id);
CREATE INDEX IF NOT EXISTS idx_ledger_entry_account_id    ON ledger_entry(account_id);
CREATE INDEX IF NOT EXISTS idx_txn_src_wallet_id          ON transaction(src_wallet_id);
CREATE INDEX IF NOT EXISTS idx_txn_dst_wallet_id          ON transaction(dst_wallet_id);
CREATE INDEX IF NOT EXISTS idx_admin_topup_wallet_created ON admin_topup_audit(wallet_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_admin_topup_admin_created  ON admin_topup_audit(admin_user_id, created_at DESC);

-- =========
-- Row Level Security (RLS)
-- =========
ALTER TABLE wallet       ENABLE ROW LEVEL SECURITY;
ALTER TABLE account      ENABLE ROW LEVEL SECURITY;
ALTER TABLE transaction  ENABLE ROW LEVEL SECURITY;
ALTER TABLE ledger_entry ENABLE ROW LEVEL SECURITY;
ALTER TABLE admin_topup_audit ENABLE ROW LEVEL SECURITY;

-- wallet rows visible only to owner (owner matches custom GUC app.current_user_id)
DROP POLICY IF EXISTS wallet_owner_isolation ON wallet;
CREATE POLICY wallet_owner_isolation ON wallet
  USING (owner_user_id::text = current_setting('app.current_user_id', true));

-- account rows visible if the wallet belongs to current user
DROP POLICY IF EXISTS account_wallet_owner_isolation ON account;
CREATE POLICY account_wallet_owner_isolation ON account
  USING (
    wallet_id IN (
      SELECT w.id FROM wallet w
      WHERE w.owner_user_id::text = current_setting('app.current_user_id', true)
    )
  );

-- transactions visible if user owns src or dst wallet
DROP POLICY IF EXISTS txn_visibility ON transaction;
CREATE POLICY txn_visibility ON transaction
  USING (
    src_wallet_id IN (SELECT id FROM wallet WHERE owner_user_id::text = current_setting('app.current_user_id', true))
    OR
    dst_wallet_id IN (SELECT id FROM wallet WHERE owner_user_id::text = current_setting('app.current_user_id', true))
  );

-- ledger entries visible if their account belongs to the current user's wallet(s)
DROP POLICY IF EXISTS ledger_account_owner_isolation ON ledger_entry;
CREATE POLICY ledger_account_owner_isolation ON ledger_entry
  USING (
    account_id IN (
      SELECT a.id
      FROM account a
      JOIN wallet w ON w.id = a.wallet_id
      WHERE w.owner_user_id::text = current_setting('app.current_user_id', true)
    )
  );

DROP POLICY IF EXISTS admin_topup_restrict ON admin_topup_audit;
CREATE POLICY admin_topup_restrict ON admin_topup_audit
  USING (false)
  WITH CHECK (false);

-- =========
-- Grants (tables only; UUID defaults don't need sequences)
-- =========
GRANT CONNECT ON DATABASE walletdb TO app_role;
GRANT USAGE ON SCHEMA public TO app_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_role;

-- ======================================
-- Helper function: upsert user + default wallet/account (email-merge safe)
-- ======================================
CREATE OR REPLACE FUNCTION ensure_user_and_wallet(p_user_id UUID, p_email TEXT)
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
  v_existing_id UUID;
  v_wallet_id   UUID;
  v_cash_acc_id UUID;
  v_has_entries BIGINT;
  v_txn_id      UUID;
  v_old_phone   TEXT;
  v_old_name    TEXT;
  v_desired_currencies TEXT[] := ARRAY['SGD','JPY','USD'];
  v_initial_credits    BIGINT[] := ARRAY[10000, 1200000, 10000];
  i INT;
BEGIN
  -- If email belongs to another id, migrate that user's data to this id
  SELECT id INTO v_existing_id
  FROM app_user
  WHERE email = p_email
  LIMIT 1;

  IF v_existing_id IS NOT NULL AND v_existing_id <> p_user_id THEN
    -- Copy details from existing user (if present)
    SELECT phone, name INTO v_old_phone, v_old_name FROM app_user WHERE id = v_existing_id;

    -- 1) Ensure a placeholder row exists for the new id so FK updates won't fail
    INSERT INTO app_user (id, email, phone, name, status)
    VALUES (p_user_id, NULL, v_old_phone, v_old_name, 'active')
    ON CONFLICT (id) DO UPDATE
      SET phone  = COALESCE(EXCLUDED.phone, app_user.phone),
          name   = COALESCE(EXCLUDED.name, app_user.name),
          status = 'active';

    -- 2) Repoint all child rows to the new id (avoid FK violations)
    UPDATE wallet       SET owner_user_id = p_user_id WHERE owner_user_id = v_existing_id;
    UPDATE transaction  SET initiated_by  = p_user_id WHERE initiated_by  = v_existing_id;
    UPDATE admin_topup_audit SET admin_user_id = p_user_id WHERE admin_user_id = v_existing_id;

    -- 3) Remove the old user row now that nothing references it
    DELETE FROM app_user WHERE id = v_existing_id;

    -- 4) Set final email on the new row (unique constraint is now free)
    UPDATE app_user SET email = p_email, status = 'active' WHERE id = p_user_id;

  ELSE
    -- Normal upsert by id
    INSERT INTO app_user(id, email, status)
      VALUES (p_user_id, p_email, 'active')
    ON CONFLICT (id) DO UPDATE
      SET email = EXCLUDED.email, status = 'active';
  END IF;

  IF array_length(v_desired_currencies, 1) IS DISTINCT FROM array_length(v_initial_credits, 1) THEN
    RAISE EXCEPTION 'Configuration mismatch: currencies and initial credits length differ';
  END IF;

  FOR i IN 1 .. array_length(v_desired_currencies, 1) LOOP
    SELECT w.id
      INTO v_wallet_id
    FROM wallet w
    WHERE w.owner_user_id = p_user_id
      AND w.currency = v_desired_currencies[i]
    ORDER BY w.created_at
    LIMIT 1;

    IF v_wallet_id IS NULL THEN
      INSERT INTO wallet (owner_user_id, type, currency, status)
        VALUES (p_user_id, 'customer', v_desired_currencies[i], 'active')
        RETURNING id INTO v_wallet_id;
    END IF;

    INSERT INTO account (wallet_id, type)
    SELECT v_wallet_id, 'cash'
    WHERE NOT EXISTS (
      SELECT 1 FROM account WHERE wallet_id = v_wallet_id AND type = 'cash'
    );

    SELECT COUNT(*) INTO v_has_entries
    FROM ledger_entry le
    JOIN account a ON a.id = le.account_id
    WHERE a.wallet_id = v_wallet_id;

    IF COALESCE(v_has_entries, 0) = 0 THEN
      SELECT id INTO v_cash_acc_id FROM account WHERE wallet_id = v_wallet_id AND type = 'cash' LIMIT 1;

      INSERT INTO transaction (src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, completed_at)
      VALUES (NULL, v_wallet_id, v_initial_credits[i], v_desired_currencies[i], 'completed', p_user_id, now())
      RETURNING id INTO v_txn_id;

      INSERT INTO ledger_entry (txn_id, account_id, amount_cents, direction)
      VALUES (v_txn_id, v_cash_acc_id, v_initial_credits[i], 'credit');
    END IF;
  END LOOP;
END;
$$;

-- ===========================
-- Balance function (BIGINT cents)
-- ===========================
CREATE OR REPLACE FUNCTION wallet_balance(p_wallet_id UUID)
RETURNS BIGINT
LANGUAGE sql
AS $$
  SELECT COALESCE(
    SUM(
      CASE WHEN le.direction = 'credit'
           THEN le.amount_cents
           ELSE -le.amount_cents
      END
    ), 0
  )
  FROM ledger_entry le
  JOIN account a ON a.id = le.account_id
  WHERE a.wallet_id = p_wallet_id
    AND a.type = 'cash';
$$;

-- =======================================
-- Convenience view: my wallets + balances
-- (RLS on wallet/account/ledger_entry applies)
-- =======================================
DROP VIEW IF EXISTS my_wallets_with_balance;
CREATE VIEW my_wallets_with_balance AS
SELECT
  w.id,
  w.owner_user_id,
  w.type,
  w.currency,
  w.status,
  w.created_at,
  wallet_balance(w.id) AS balance_cents
FROM wallet w;

-- =======================================
-- Send function (double-entry posting)
-- =======================================
CREATE OR REPLACE FUNCTION send_between_wallets(
  p_src_wallet   UUID,
  p_dst_wallet   UUID,
  p_amount_cents BIGINT,
  p_currency     TEXT,
  p_initiated_by UUID
) RETURNS UUID
LANGUAGE plpgsql
AS $$
DECLARE
  v_src_acc   UUID;
  v_dst_acc   UUID;
  v_txn_id    UUID;
  v_src_bal   BIGINT;
  v_src_curr  TEXT;
  v_dst_curr  TEXT;
BEGIN
  IF p_amount_cents <= 0 THEN
    RAISE EXCEPTION 'amount must be > 0';
  END IF;

  -- Currencies must match wallets
  SELECT currency INTO v_src_curr FROM wallet WHERE id = p_src_wallet;
  SELECT currency INTO v_dst_curr FROM wallet WHERE id = p_dst_wallet;

  IF v_src_curr IS NULL OR v_dst_curr IS NULL THEN
    RAISE EXCEPTION 'source or destination wallet not found';
  END IF;

  IF v_src_curr <> p_currency OR v_dst_curr <> p_currency THEN
    RAISE EXCEPTION 'currency mismatch (src=%, dst=%, req=%)', v_src_curr, v_dst_curr, p_currency;
  END IF;

  -- Current balance check
  v_src_bal := wallet_balance(p_src_wallet);
  IF v_src_bal < p_amount_cents THEN
    RAISE EXCEPTION 'insufficient funds (have %, need %)', v_src_bal, p_amount_cents;
  END IF;

  -- Resolve cash accounts and lock in stable order to avoid deadlocks
  SELECT a.id INTO v_src_acc
  FROM account a WHERE a.wallet_id = p_src_wallet AND a.type = 'cash' FOR UPDATE;

  SELECT a.id INTO v_dst_acc
  FROM account a WHERE a.wallet_id = p_dst_wallet AND a.type = 'cash' FOR UPDATE;

  IF v_src_acc IS NULL OR v_dst_acc IS NULL THEN
    RAISE EXCEPTION 'cash account missing for one of the wallets';
  END IF;

  -- Create transaction
  INSERT INTO transaction (src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, completed_at)
  VALUES (p_src_wallet, p_dst_wallet, p_amount_cents, p_currency, 'completed', p_initiated_by, now())
  RETURNING id INTO v_txn_id;

  -- Post double-entry: debit source (reduce), credit destination (increase)
  INSERT INTO ledger_entry (txn_id, account_id, amount_cents, direction)
  VALUES
    (v_txn_id, v_src_acc, p_amount_cents, 'debit'),
    (v_txn_id, v_dst_acc, p_amount_cents, 'credit');

  RETURN v_txn_id;
END;
$$;

-- =======================================
-- Admin top-up helper (SECURITY DEFINER)
-- =======================================
CREATE OR REPLACE FUNCTION admin_top_up_wallet(
  p_wallet_id UUID,
  p_amount_cents BIGINT,
  p_currency TEXT,
  p_admin_id UUID,
  p_reason TEXT DEFAULT NULL,
  p_max_amount_cents BIGINT DEFAULT 5000000,
  p_wallet_daily_limit INT DEFAULT 3,
  p_admin_daily_limit INT DEFAULT 10
)
RETURNS TABLE (
  tx_id UUID,
  new_balance_cents BIGINT,
  wallet_remaining INT,
  admin_remaining INT
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_wallet_currency TEXT;
  v_cash_acc UUID;
  v_tx_id UUID;
  v_recent_wallet_count INT := 0;
  v_recent_admin_count INT := 0;
  v_wallet_remaining INT := 0;
  v_admin_remaining INT := 0;
BEGIN
  IF p_amount_cents <= 0 THEN
    RAISE EXCEPTION 'amount must be > 0';
  END IF;

  IF p_max_amount_cents IS NULL OR p_max_amount_cents <= 0 THEN
    RAISE EXCEPTION 'configured maximum must be positive';
  END IF;

  IF p_amount_cents > p_max_amount_cents THEN
    RAISE EXCEPTION 'amount exceeds configured maximum of %', p_max_amount_cents;
  END IF;

  SELECT currency INTO v_wallet_currency
  FROM wallet
  WHERE id = p_wallet_id;

  IF v_wallet_currency IS NULL THEN
    RAISE EXCEPTION 'wallet not found';
  END IF;

  IF upper(v_wallet_currency) <> upper(p_currency) THEN
    RAISE EXCEPTION 'currency mismatch (wallet=%, requested=%)', v_wallet_currency, p_currency;
  END IF;

  IF p_wallet_daily_limit > 0 THEN
    SELECT COALESCE(COUNT(*), 0) INTO v_recent_wallet_count
    FROM admin_topup_audit
    WHERE wallet_id = p_wallet_id
      AND created_at >= now() - interval '1 day';

    IF v_recent_wallet_count >= p_wallet_daily_limit THEN
      RAISE EXCEPTION 'daily top-up limit reached for wallet (max % per 24h)', p_wallet_daily_limit;
    END IF;
  END IF;

  IF p_admin_daily_limit > 0 THEN
    SELECT COALESCE(COUNT(*), 0) INTO v_recent_admin_count
    FROM admin_topup_audit
    WHERE admin_user_id = p_admin_id
      AND created_at >= now() - interval '1 day';

    IF v_recent_admin_count >= p_admin_daily_limit THEN
      RAISE EXCEPTION 'daily top-up limit reached for admin (max % per 24h)', p_admin_daily_limit;
    END IF;
  END IF;

  SELECT a.id INTO v_cash_acc
  FROM account a
  WHERE a.wallet_id = p_wallet_id
    AND a.type = 'cash'
  FOR UPDATE;

  IF v_cash_acc IS NULL THEN
    RAISE EXCEPTION 'cash account missing for wallet %', p_wallet_id;
  END IF;

  INSERT INTO transaction (src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, completed_at)
  VALUES (NULL, p_wallet_id, p_amount_cents, v_wallet_currency, 'completed', p_admin_id, now())
  RETURNING id INTO v_tx_id;

  INSERT INTO ledger_entry (txn_id, account_id, amount_cents, direction)
  VALUES (v_tx_id, v_cash_acc, p_amount_cents, 'credit');

  INSERT INTO admin_topup_audit (admin_user_id, wallet_id, amount_cents, currency, reason)
  VALUES (p_admin_id, p_wallet_id, p_amount_cents, v_wallet_currency, NULLIF(trim(p_reason), ''));

  IF p_wallet_daily_limit > 0 THEN
    v_wallet_remaining := GREATEST(0, p_wallet_daily_limit - v_recent_wallet_count - 1);
  ELSE
    v_wallet_remaining := 0;
  END IF;

  IF p_admin_daily_limit > 0 THEN
    v_admin_remaining := GREATEST(0, p_admin_daily_limit - v_recent_admin_count - 1);
  ELSE
    v_admin_remaining := 0;
  END IF;

  RETURN QUERY
  SELECT v_tx_id,
         wallet_balance(p_wallet_id),
         v_wallet_remaining,
         v_admin_remaining;
END;
$$;

GRANT EXECUTE ON FUNCTION admin_top_up_wallet(UUID, BIGINT, TEXT, UUID, TEXT, BIGINT, INT, INT) TO app_role;

-- ===========================
-- (Optional) Comments
-- ===========================
COMMENT ON FUNCTION wallet_balance(UUID) IS 'Returns current cash balance (in cents) for a wallet via ledger entries';
COMMENT ON FUNCTION send_between_wallets(UUID, UUID, BIGINT, TEXT, UUID) IS 'Creates a completed transaction and posts debit/credit ledger entries';

-- ===========================
-- Done
-- ===========================

-- =======================================
-- User transaction history (SECURITY DEFINER)
-- Returns counterpart usernames even with RLS enabled
-- =======================================
CREATE OR REPLACE FUNCTION user_txn_history(p_user_id UUID, p_limit INT DEFAULT 50)
RETURNS TABLE (
  id UUID,
  created_at TIMESTAMPTZ,
  amount_cents BIGINT,
  currency TEXT,
  src_wallet_id UUID,
  dst_wallet_id UUID,
  src_wallet_label TEXT,
  dst_wallet_label TEXT,
  src_user_id UUID,
  dst_user_id UUID,
  src_email TEXT,
  dst_email TEXT,
  src_name TEXT,
  dst_name TEXT
)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT t.id,
         t.created_at,
         t.amount_cents,
         t.currency,
         t.src_wallet_id,
         t.dst_wallet_id,
         CASE WHEN t.src_wallet_id IS NULL THEN 'Initial top-up' ELSE t.src_wallet_id::text END AS src_wallet_label,
         t.dst_wallet_id::text AS dst_wallet_label,
         sw.owner_user_id AS src_user_id,
         dw.owner_user_id AS dst_user_id,
         su.email AS src_email,
         du.email AS dst_email,
         CASE WHEN t.src_wallet_id IS NULL THEN 'Initial top-up' ELSE su.name END AS src_name,
         du.name  AS dst_name
  FROM transaction t
  LEFT JOIN wallet    sw ON sw.id = t.src_wallet_id
  LEFT JOIN wallet    dw ON dw.id = t.dst_wallet_id
  LEFT JOIN app_user  su ON su.id = sw.owner_user_id
  LEFT JOIN app_user  du ON du.id = dw.owner_user_id
  WHERE (
    t.src_wallet_id IN (SELECT id FROM wallet WHERE owner_user_id = p_user_id)
    OR
    t.dst_wallet_id IN (SELECT id FROM wallet WHERE owner_user_id = p_user_id)
  )
  ORDER BY t.created_at DESC
  LIMIT GREATEST(1, LEAST(p_limit, 200));
$$;

GRANT EXECUTE ON FUNCTION user_txn_history(UUID, INT) TO app_role;

-- =======================================
-- Admin: wallets overview across all users (SECURITY DEFINER)
-- =======================================
CREATE OR REPLACE FUNCTION admin_wallets_overview(p_limit INT DEFAULT 10000)
RETURNS TABLE (
  user_id UUID,
  email TEXT,
  user_created_at TIMESTAMPTZ,
  wallet_id UUID,
  wallet_type TEXT,
  currency TEXT,
  balance_cents BIGINT
)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT u.id        AS user_id,
         u.email     AS email,
         u.created_at AS user_created_at,
         w.id        AS wallet_id,
         w.type      AS wallet_type,
         w.currency  AS currency,
         wallet_balance(w.id) AS balance_cents
  FROM wallet w
  JOIN app_user u ON u.id = w.owner_user_id
  ORDER BY u.created_at DESC, w.created_at DESC
  LIMIT GREATEST(1, LEAST(p_limit, 100000));
$$;

GRANT EXECUTE ON FUNCTION admin_wallets_overview(INT) TO app_role;

-- =======================================
-- Helper: ensure roles for a user (idempotent)
-- =======================================
CREATE OR REPLACE FUNCTION ensure_user_roles(p_user_id UUID, p_roles TEXT[])
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE r TEXT;
BEGIN
  -- Remove roles no longer present
  DELETE FROM app_user_role
   WHERE user_id = p_user_id
     AND role <> ALL(p_roles);

  -- Insert any missing roles from p_roles
  FOREACH r IN ARRAY p_roles LOOP
    IF r IN ('customer','merchant','admin','External Auditor') THEN
      INSERT INTO app_user_role(user_id, role)
      VALUES (p_user_id, r)
      ON CONFLICT (user_id, role) DO NOTHING;
    END IF;
  END LOOP;
END;
$$;

GRANT EXECUTE ON FUNCTION ensure_user_roles(UUID, TEXT[]) TO app_role;

-- =======================================
-- Helper: ensure wallet type matches role (idempotent)
-- =======================================
CREATE OR REPLACE FUNCTION ensure_wallet_type(p_user_id UUID, p_type TEXT)
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
  v_wallet_id UUID;
  v_current_type TEXT;
BEGIN
  IF p_type NOT IN ('customer','merchant','admin','External Auditor') THEN
    RETURN;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM wallet WHERE owner_user_id = p_user_id
  ) THEN
    PERFORM ensure_user_and_wallet(
      p_user_id,
      (SELECT email FROM app_user WHERE id = p_user_id LIMIT 1)
    );
  END IF;

  FOR v_wallet_id, v_current_type IN
    SELECT id, type FROM wallet WHERE owner_user_id = p_user_id
  LOOP
    IF v_current_type <> p_type THEN
      UPDATE wallet SET type = p_type WHERE id = v_wallet_id;
    END IF;

    INSERT INTO account (wallet_id, type)
    SELECT v_wallet_id, 'cash'
    WHERE NOT EXISTS (
      SELECT 1 FROM account WHERE wallet_id = v_wallet_id AND type = 'cash'
    );
  END LOOP;
END;
$$;

GRANT EXECUTE ON FUNCTION ensure_wallet_type(UUID, TEXT) TO app_role;

-- Ensure all existing users have the required currency wallets (idempotent)
DO $$
DECLARE
  r RECORD;
BEGIN
  FOR r IN SELECT id, email FROM app_user LOOP
    PERFORM ensure_user_and_wallet(r.id, r.email);
  END LOOP;
END;
$$;
