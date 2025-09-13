# Database/Data-Level Security Implementation Guide

This guide shows how the backend enforces data integrity and protection using PostgreSQL features and application glue.

## Overview
- TLS for DB connections (in-transit)
- pgcrypto for column encryption (at-rest)
- Argon2id for user password hashing (auth)
- RBAC with roles and least privilege
- Row-Level Security (RLS) using a per-session GUC `app.current_user_id`
- Double-entry ledger invariants with deferred constraint trigger
- Auditing extensions enabled (pgaudit), monitoring (pg_stat_statements)

## Prerequisites
- PostgreSQL 14+
- Alembic configured (already in repo)
- Set env variables:
  - `DB_REQUIRE_TLS=true` (prod)
  - `DB_SSLROOTCERT=/path/to/ca.crt` (if using custom CA)
  - `DB_PGCRYPTO_KEY` (strong symmetric key from AWS Secrets Manager/KMS)

## Steps

1. Apply migrations
   - Ensure DB is reachable via `DATABASE_URL` in `.env`
   - Run Alembic upgrade to head to create tables, enable extensions, RLS, and ledger objects.

2. Configure roles
   - Execute `backend/db_security_roles.sql` as DBA to create group roles and `app_user_role` with NOINHERIT.

3. RLS context from app
   - The app sets `app.current_user_id` per request using `X-User-Id` header (demo). Replace with real auth subject.
   - Code: `app/dependencies.py` sets the GUC on the current DB connection.

4. Column encryption
   - `User.phone` is stored encrypted using `pgcrypto` via custom SQLAlchemy type `EncryptedText`.
   - Provide `DB_PGCRYPTO_KEY` via secret manager; changing key requires re-encryption strategy.

5. Password hashing
   - Store password hashes using Argon2id (utility not shown here; use `argon2-cffi`).

6. Auditing & logging
   - `pgaudit` extension is enabled in migration. Configure server `postgresql.conf` for `pgaudit.log='write'` (DBA action).

7. Backups & WAL
   - Use RDS automated backups or `pg_basebackup` + WAL archiving.

## Testing RLS quickly
```
psql $DATABASE_URL
SELECT set_config('app.current_user_id', '00000000-0000-0000-0000-000000000001', true);
SELECT * FROM wallet; -- should see only rows owned by that user
```

## Notes
- Ensure server-side config enforces TLS 1.2+: `ssl=on`, `ssl_min_protocol_version='TLSv1.2'`.
- Use SCRAM-SHA-256 server-wide: `password_encryption='scram-sha-256'`.
