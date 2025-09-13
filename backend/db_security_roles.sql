-- RBAC and schema hardening script (run as superuser/DBA)
-- Adjust role names/passwords to your environment

-- Authentication: enforce SCRAM-SHA-256 at server postgresql.conf level:
--   password_encryption = 'scram-sha-256'

REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Group roles (no login)
CREATE ROLE app_read NOLOGIN;
CREATE ROLE app_write NOLOGIN;
CREATE ROLE app_admin NOLOGIN;

-- Application login role with NOINHERIT; grant minimal privileges explicitly
CREATE ROLE app_user_role LOGIN PASSWORD 'replace-me' NOINHERIT;
GRANT USAGE ON SCHEMA public TO app_user_role;

-- Grant object-level privileges via groups
GRANT USAGE ON SCHEMA public TO app_read, app_write, app_admin;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_read;
GRANT INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_write;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_admin;

-- Make future tables inherit least-privilege posture
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO app_read;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT INSERT, UPDATE, DELETE ON TABLES TO app_write;

-- Column-level restrictions (example: restrict SELECT on PII columns)
-- Postgres doesn't support per-column SELECT grants universally; use views or encryption.
-- Example: create view exposing only non-PII columns if needed.

-- RLS is defined in migration 0002; ensure application sets GUC app.current_user_id per request.
