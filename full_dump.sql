--
-- PostgreSQL database dump
--

\restrict cHhARKqbzv8qD8Jo4cJUNyYWTm1CwFIuRQaHFx5zEUeqji2YJoCOsSvzIZfShZO

-- Dumped from database version 16.10 (Debian 16.10-1.pgdg13+1)
-- Dumped by pg_dump version 16.10 (Debian 16.10-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: citext; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS citext WITH SCHEMA public;


--
-- Name: EXTENSION citext; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION citext IS 'data type for case-insensitive character strings';


--
-- Name: pgcrypto; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA public;


--
-- Name: EXTENSION pgcrypto; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION pgcrypto IS 'cryptographic functions';


--
-- Name: admin_wallets_overview(integer); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.admin_wallets_overview(p_limit integer DEFAULT 10000) RETURNS TABLE(user_id uuid, email text, user_created_at timestamp with time zone, wallet_id uuid, wallet_type text, currency text, balance_cents bigint)
    LANGUAGE sql SECURITY DEFINER
    SET search_path TO 'public'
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


ALTER FUNCTION public.admin_wallets_overview(p_limit integer) OWNER TO wallet;

--
-- Name: ensure_user_and_wallet(uuid, text); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.ensure_user_and_wallet(p_user_id uuid, p_email text) RETURNS void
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

  -- Ensure there is exactly one 'cash' account wallet for this user
  SELECT w.id
  INTO v_wallet_id
  FROM wallet w
  WHERE w.owner_user_id = p_user_id
  LIMIT 1;

  IF v_wallet_id IS NULL THEN
    INSERT INTO wallet (owner_user_id, type, currency, status)
      VALUES (p_user_id, 'customer', 'SGD', 'active')
      RETURNING id INTO v_wallet_id;

    INSERT INTO account (wallet_id, type) VALUES (v_wallet_id, 'cash');
  ELSE
    -- Ensure the cash account exists (idempotent)
    INSERT INTO account (wallet_id, type)
    SELECT v_wallet_id, 'cash'
    WHERE NOT EXISTS (
      SELECT 1 FROM account WHERE wallet_id = v_wallet_id AND type = 'cash'
    );
  END IF;

  -- One-time initial credit of SGD 100.00 if no ledger entries yet for this wallet
  SELECT COUNT(*) INTO v_has_entries
  FROM ledger_entry le
  JOIN account a ON a.id = le.account_id
  WHERE a.wallet_id = v_wallet_id;

  IF COALESCE(v_has_entries, 0) = 0 THEN
    -- Resolve cash account id
    SELECT id INTO v_cash_acc_id FROM account WHERE wallet_id = v_wallet_id AND type = 'cash' LIMIT 1;

    -- Create a transaction row (dst only) and credit the wallet by 100 SGD
    INSERT INTO transaction (src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, completed_at)
    VALUES (NULL, v_wallet_id, 10000, 'SGD', 'completed', p_user_id, now())
    RETURNING id INTO v_txn_id;

    INSERT INTO ledger_entry (txn_id, account_id, amount_cents, direction)
    VALUES (v_txn_id, v_cash_acc_id, 10000, 'credit');
  END IF;
END;
$$;


ALTER FUNCTION public.ensure_user_and_wallet(p_user_id uuid, p_email text) OWNER TO wallet;

--
-- Name: ensure_user_roles(uuid, text[]); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.ensure_user_roles(p_user_id uuid, p_roles text[]) RETURNS void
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
    IF r IN ('customer','merchant','admin','regulator') THEN
      INSERT INTO app_user_role(user_id, role)
      VALUES (p_user_id, r)
      ON CONFLICT (user_id, role) DO NOTHING;
    END IF;
  END LOOP;
END;
$$;


ALTER FUNCTION public.ensure_user_roles(p_user_id uuid, p_roles text[]) OWNER TO wallet;

--
-- Name: ensure_wallet_type(uuid, text); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.ensure_wallet_type(p_user_id uuid, p_type text) RETURNS void
    LANGUAGE plpgsql
    AS $$
DECLARE
  v_wallet_id UUID;
  v_current_type TEXT;
BEGIN
  IF p_type NOT IN ('customer','merchant','admin','regulator') THEN
    RETURN;
  END IF;

  SELECT id, type INTO v_wallet_id, v_current_type
  FROM wallet
  WHERE owner_user_id = p_user_id
  LIMIT 1;

  IF v_wallet_id IS NULL THEN
    INSERT INTO wallet (owner_user_id, type, currency, status)
    VALUES (p_user_id, p_type, 'SGD', 'active')
    RETURNING id INTO v_wallet_id;
  ELSIF v_current_type <> p_type THEN
    UPDATE wallet SET type = p_type WHERE id = v_wallet_id;
  END IF;

  -- Ensure the cash account exists
  INSERT INTO account (wallet_id, type)
  SELECT v_wallet_id, 'cash'
  WHERE NOT EXISTS (
    SELECT 1 FROM account WHERE wallet_id = v_wallet_id AND type = 'cash'
  );
END;
$$;


ALTER FUNCTION public.ensure_wallet_type(p_user_id uuid, p_type text) OWNER TO wallet;

--
-- Name: send_between_wallets(uuid, uuid, bigint, text, uuid); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.send_between_wallets(p_src_wallet uuid, p_dst_wallet uuid, p_amount_cents bigint, p_currency text, p_initiated_by uuid) RETURNS uuid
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


ALTER FUNCTION public.send_between_wallets(p_src_wallet uuid, p_dst_wallet uuid, p_amount_cents bigint, p_currency text, p_initiated_by uuid) OWNER TO wallet;

--
-- Name: FUNCTION send_between_wallets(p_src_wallet uuid, p_dst_wallet uuid, p_amount_cents bigint, p_currency text, p_initiated_by uuid); Type: COMMENT; Schema: public; Owner: wallet
--

COMMENT ON FUNCTION public.send_between_wallets(p_src_wallet uuid, p_dst_wallet uuid, p_amount_cents bigint, p_currency text, p_initiated_by uuid) IS 'Creates a completed transaction and posts debit/credit ledger entries';


--
-- Name: user_txn_history(uuid, integer); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.user_txn_history(p_user_id uuid, p_limit integer DEFAULT 50) RETURNS TABLE(id uuid, created_at timestamp with time zone, amount_cents bigint, currency text, src_wallet_id uuid, dst_wallet_id uuid, src_wallet_label text, dst_wallet_label text, src_user_id uuid, dst_user_id uuid, src_email text, dst_email text, src_name text, dst_name text)
    LANGUAGE sql SECURITY DEFINER
    SET search_path TO 'public'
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


ALTER FUNCTION public.user_txn_history(p_user_id uuid, p_limit integer) OWNER TO wallet;

--
-- Name: wallet_balance(uuid); Type: FUNCTION; Schema: public; Owner: wallet
--

CREATE FUNCTION public.wallet_balance(p_wallet_id uuid) RETURNS bigint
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


ALTER FUNCTION public.wallet_balance(p_wallet_id uuid) OWNER TO wallet;

--
-- Name: FUNCTION wallet_balance(p_wallet_id uuid); Type: COMMENT; Schema: public; Owner: wallet
--

COMMENT ON FUNCTION public.wallet_balance(p_wallet_id uuid) IS 'Returns current cash balance (in cents) for a wallet via ledger entries';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: account; Type: TABLE; Schema: public; Owner: wallet
--

CREATE TABLE public.account (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    wallet_id uuid,
    type text,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT account_type_check CHECK ((type = 'cash'::text))
);


ALTER TABLE public.account OWNER TO wallet;

--
-- Name: app_user; Type: TABLE; Schema: public; Owner: wallet
--

CREATE TABLE public.app_user (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    email public.citext,
    phone text,
    name text,
    status text,
    created_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.app_user OWNER TO wallet;

--
-- Name: app_user_role; Type: TABLE; Schema: public; Owner: wallet
--

CREATE TABLE public.app_user_role (
    user_id uuid NOT NULL,
    role text NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT app_user_role_role_check CHECK ((role = ANY (ARRAY['customer'::text, 'merchant'::text, 'admin'::text, 'regulator'::text])))
);


ALTER TABLE public.app_user_role OWNER TO wallet;

--
-- Name: ledger_entry; Type: TABLE; Schema: public; Owner: wallet
--

CREATE TABLE public.ledger_entry (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    txn_id uuid,
    account_id uuid,
    amount_cents bigint NOT NULL,
    direction text,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT ledger_entry_direction_check CHECK ((direction = ANY (ARRAY['debit'::text, 'credit'::text])))
);


ALTER TABLE public.ledger_entry OWNER TO wallet;

--
-- Name: wallet; Type: TABLE; Schema: public; Owner: wallet
--

CREATE TABLE public.wallet (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    owner_user_id uuid,
    type text,
    currency text DEFAULT 'SGD'::text,
    status text,
    created_at timestamp with time zone DEFAULT now(),
    CONSTRAINT wallet_type_check CHECK ((type = ANY (ARRAY['customer'::text, 'merchant'::text, 'admin'::text, 'regulator'::text])))
);


ALTER TABLE public.wallet OWNER TO wallet;

--
-- Name: my_wallets_with_balance; Type: VIEW; Schema: public; Owner: wallet
--

CREATE VIEW public.my_wallets_with_balance AS
 SELECT id,
    owner_user_id,
    type,
    currency,
    status,
    created_at,
    public.wallet_balance(id) AS balance_cents
   FROM public.wallet w;


ALTER VIEW public.my_wallets_with_balance OWNER TO wallet;

--
-- Name: transaction; Type: TABLE; Schema: public; Owner: wallet
--

CREATE TABLE public.transaction (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    src_wallet_id uuid,
    dst_wallet_id uuid,
    amount_cents bigint,
    currency text,
    status text,
    initiated_by uuid,
    created_at timestamp with time zone DEFAULT now(),
    completed_at timestamp with time zone,
    CONSTRAINT transaction_amount_cents_check CHECK ((amount_cents > 0)),
    CONSTRAINT transaction_status_check CHECK ((status = ANY (ARRAY['pending'::text, 'completed'::text, 'failed'::text])))
);


ALTER TABLE public.transaction OWNER TO wallet;

--
-- Data for Name: account; Type: TABLE DATA; Schema: public; Owner: wallet
--

COPY public.account (id, wallet_id, type, created_at) FROM stdin;
630188d8-092a-4cb1-bec6-f1fa27317c8a	04f19f4a-0b4e-4b59-a114-10e6d22537dd	cash	2025-10-20 19:44:32.009478+00
\.


--
-- Data for Name: app_user; Type: TABLE DATA; Schema: public; Owner: wallet
--

COPY public.app_user (id, email, phone, name, status, created_at) FROM stdin;
73b03c84-5535-5213-96f3-ed636c970acf	123@gmail.com	\N	\N	active	2025-10-20 19:44:32.009478+00
\.


--
-- Data for Name: app_user_role; Type: TABLE DATA; Schema: public; Owner: wallet
--

COPY public.app_user_role (user_id, role, created_at) FROM stdin;
73b03c84-5535-5213-96f3-ed636c970acf	customer	2025-10-20 19:44:32.009478+00
\.


--
-- Data for Name: ledger_entry; Type: TABLE DATA; Schema: public; Owner: wallet
--

COPY public.ledger_entry (id, txn_id, account_id, amount_cents, direction, created_at) FROM stdin;
aae0d958-70e1-4ca0-922e-785957584925	fe3ba0d5-abe6-4939-a9b8-43aa8a4483de	630188d8-092a-4cb1-bec6-f1fa27317c8a	10000	credit	2025-10-20 19:44:32.009478+00
\.


--
-- Data for Name: transaction; Type: TABLE DATA; Schema: public; Owner: wallet
--

COPY public.transaction (id, src_wallet_id, dst_wallet_id, amount_cents, currency, status, initiated_by, created_at, completed_at) FROM stdin;
fe3ba0d5-abe6-4939-a9b8-43aa8a4483de	\N	04f19f4a-0b4e-4b59-a114-10e6d22537dd	10000	SGD	completed	73b03c84-5535-5213-96f3-ed636c970acf	2025-10-20 19:44:32.009478+00	2025-10-20 19:44:32.009478+00
\.


--
-- Data for Name: wallet; Type: TABLE DATA; Schema: public; Owner: wallet
--

COPY public.wallet (id, owner_user_id, type, currency, status, created_at) FROM stdin;
04f19f4a-0b4e-4b59-a114-10e6d22537dd	73b03c84-5535-5213-96f3-ed636c970acf	customer	SGD	active	2025-10-20 19:44:32.009478+00
\.


--
-- Name: account account_pkey; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT account_pkey PRIMARY KEY (id);


--
-- Name: account account_wallet_type_unique; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT account_wallet_type_unique UNIQUE (wallet_id, type);


--
-- Name: app_user app_user_email_key; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.app_user
    ADD CONSTRAINT app_user_email_key UNIQUE (email);


--
-- Name: app_user app_user_pkey; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.app_user
    ADD CONSTRAINT app_user_pkey PRIMARY KEY (id);


--
-- Name: app_user_role app_user_role_pkey; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.app_user_role
    ADD CONSTRAINT app_user_role_pkey PRIMARY KEY (user_id, role);


--
-- Name: ledger_entry ledger_entry_pkey; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.ledger_entry
    ADD CONSTRAINT ledger_entry_pkey PRIMARY KEY (id);


--
-- Name: transaction transaction_pkey; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.transaction
    ADD CONSTRAINT transaction_pkey PRIMARY KEY (id);


--
-- Name: wallet wallet_pkey; Type: CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.wallet
    ADD CONSTRAINT wallet_pkey PRIMARY KEY (id);


--
-- Name: idx_account_wallet_id; Type: INDEX; Schema: public; Owner: wallet
--

CREATE INDEX idx_account_wallet_id ON public.account USING btree (wallet_id);


--
-- Name: idx_ledger_entry_account_id; Type: INDEX; Schema: public; Owner: wallet
--

CREATE INDEX idx_ledger_entry_account_id ON public.ledger_entry USING btree (account_id);


--
-- Name: idx_txn_dst_wallet_id; Type: INDEX; Schema: public; Owner: wallet
--

CREATE INDEX idx_txn_dst_wallet_id ON public.transaction USING btree (dst_wallet_id);


--
-- Name: idx_txn_src_wallet_id; Type: INDEX; Schema: public; Owner: wallet
--

CREATE INDEX idx_txn_src_wallet_id ON public.transaction USING btree (src_wallet_id);


--
-- Name: account account_wallet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.account
    ADD CONSTRAINT account_wallet_id_fkey FOREIGN KEY (wallet_id) REFERENCES public.wallet(id) ON DELETE CASCADE;


--
-- Name: app_user_role app_user_role_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.app_user_role
    ADD CONSTRAINT app_user_role_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.app_user(id) ON DELETE CASCADE;


--
-- Name: ledger_entry ledger_entry_account_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.ledger_entry
    ADD CONSTRAINT ledger_entry_account_id_fkey FOREIGN KEY (account_id) REFERENCES public.account(id) ON DELETE CASCADE;


--
-- Name: ledger_entry ledger_entry_txn_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.ledger_entry
    ADD CONSTRAINT ledger_entry_txn_id_fkey FOREIGN KEY (txn_id) REFERENCES public.transaction(id) ON DELETE CASCADE;


--
-- Name: transaction transaction_dst_wallet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.transaction
    ADD CONSTRAINT transaction_dst_wallet_id_fkey FOREIGN KEY (dst_wallet_id) REFERENCES public.wallet(id);


--
-- Name: transaction transaction_initiated_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.transaction
    ADD CONSTRAINT transaction_initiated_by_fkey FOREIGN KEY (initiated_by) REFERENCES public.app_user(id);


--
-- Name: transaction transaction_src_wallet_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.transaction
    ADD CONSTRAINT transaction_src_wallet_id_fkey FOREIGN KEY (src_wallet_id) REFERENCES public.wallet(id);


--
-- Name: wallet wallet_owner_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: wallet
--

ALTER TABLE ONLY public.wallet
    ADD CONSTRAINT wallet_owner_user_id_fkey FOREIGN KEY (owner_user_id) REFERENCES public.app_user(id) ON DELETE CASCADE;


--
-- Name: account; Type: ROW SECURITY; Schema: public; Owner: wallet
--

ALTER TABLE public.account ENABLE ROW LEVEL SECURITY;

--
-- Name: account account_wallet_owner_isolation; Type: POLICY; Schema: public; Owner: wallet
--

CREATE POLICY account_wallet_owner_isolation ON public.account USING ((wallet_id IN ( SELECT w.id
   FROM public.wallet w
  WHERE ((w.owner_user_id)::text = current_setting('app.current_user_id'::text, true)))));


--
-- Name: ledger_entry ledger_account_owner_isolation; Type: POLICY; Schema: public; Owner: wallet
--

CREATE POLICY ledger_account_owner_isolation ON public.ledger_entry USING ((account_id IN ( SELECT a.id
   FROM (public.account a
     JOIN public.wallet w ON ((w.id = a.wallet_id)))
  WHERE ((w.owner_user_id)::text = current_setting('app.current_user_id'::text, true)))));


--
-- Name: ledger_entry; Type: ROW SECURITY; Schema: public; Owner: wallet
--

ALTER TABLE public.ledger_entry ENABLE ROW LEVEL SECURITY;

--
-- Name: transaction; Type: ROW SECURITY; Schema: public; Owner: wallet
--

ALTER TABLE public.transaction ENABLE ROW LEVEL SECURITY;

--
-- Name: transaction txn_visibility; Type: POLICY; Schema: public; Owner: wallet
--

CREATE POLICY txn_visibility ON public.transaction USING (((src_wallet_id IN ( SELECT wallet.id
   FROM public.wallet
  WHERE ((wallet.owner_user_id)::text = current_setting('app.current_user_id'::text, true)))) OR (dst_wallet_id IN ( SELECT wallet.id
   FROM public.wallet
  WHERE ((wallet.owner_user_id)::text = current_setting('app.current_user_id'::text, true))))));


--
-- Name: wallet; Type: ROW SECURITY; Schema: public; Owner: wallet
--

ALTER TABLE public.wallet ENABLE ROW LEVEL SECURITY;

--
-- Name: wallet wallet_owner_isolation; Type: POLICY; Schema: public; Owner: wallet
--

CREATE POLICY wallet_owner_isolation ON public.wallet USING (((owner_user_id)::text = current_setting('app.current_user_id'::text, true)));


--
-- Name: SCHEMA public; Type: ACL; Schema: -; Owner: pg_database_owner
--

GRANT USAGE ON SCHEMA public TO app_role;


--
-- Name: FUNCTION admin_wallets_overview(p_limit integer); Type: ACL; Schema: public; Owner: wallet
--

GRANT ALL ON FUNCTION public.admin_wallets_overview(p_limit integer) TO app_role;


--
-- Name: FUNCTION ensure_user_roles(p_user_id uuid, p_roles text[]); Type: ACL; Schema: public; Owner: wallet
--

GRANT ALL ON FUNCTION public.ensure_user_roles(p_user_id uuid, p_roles text[]) TO app_role;


--
-- Name: FUNCTION ensure_wallet_type(p_user_id uuid, p_type text); Type: ACL; Schema: public; Owner: wallet
--

GRANT ALL ON FUNCTION public.ensure_wallet_type(p_user_id uuid, p_type text) TO app_role;


--
-- Name: FUNCTION user_txn_history(p_user_id uuid, p_limit integer); Type: ACL; Schema: public; Owner: wallet
--

GRANT ALL ON FUNCTION public.user_txn_history(p_user_id uuid, p_limit integer) TO app_role;


--
-- Name: TABLE account; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.account TO app_role;


--
-- Name: TABLE app_user; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.app_user TO app_role;


--
-- Name: TABLE app_user_role; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.app_user_role TO app_role;


--
-- Name: TABLE ledger_entry; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.ledger_entry TO app_role;


--
-- Name: TABLE wallet; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.wallet TO app_role;


--
-- Name: TABLE my_wallets_with_balance; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.my_wallets_with_balance TO app_role;


--
-- Name: TABLE transaction; Type: ACL; Schema: public; Owner: wallet
--

GRANT SELECT,INSERT,DELETE,UPDATE ON TABLE public.transaction TO app_role;


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: public; Owner: wallet
--

ALTER DEFAULT PRIVILEGES FOR ROLE wallet IN SCHEMA public GRANT SELECT,INSERT,DELETE,UPDATE ON TABLES TO app_role;


--
-- PostgreSQL database dump complete
--

\unrestrict cHhARKqbzv8qD8Jo4cJUNyYWTm1CwFIuRQaHFx5zEUeqji2YJoCOsSvzIZfShZO

