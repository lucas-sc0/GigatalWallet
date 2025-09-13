"""
security: enable pgcrypto, RLS policies, and double-entry ledger scaffolding

Revision ID: 0002_sec_pgcrypto_rls
Revises: 0001_app_user_wallet
Create Date: 2025-09-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0002_sec_pgcrypto_rls'
down_revision: Union[str, Sequence[str], None] = '0001_app_user_wallet'
branch_labels = None
depends_on = None


def upgrade():
    # Required encryption extension (pgcrypto). If not superuser and not present, abort clearly.
    op.execute(
        """
        DO $$
        BEGIN
            IF (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) THEN
                EXECUTE 'CREATE EXTENSION IF NOT EXISTS pgcrypto';
            ELSE
                IF NOT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='pgcrypto') THEN
                    RAISE EXCEPTION 'pgcrypto extension not available and current user is not superuser';
                END IF;
            END IF;
        END$$;
        """
    )

    # Optional extensions: only if superuser, otherwise skip with NOTICE
    op.execute(
        """
        DO $$
        DECLARE is_super BOOLEAN; BEGIN
            SELECT rolsuper INTO is_super FROM pg_roles WHERE rolname=current_user;
            IF is_super THEN
                IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='pgaudit') THEN
                    EXECUTE 'CREATE EXTENSION IF NOT EXISTS pgaudit';
                ELSE
                    RAISE NOTICE 'pgaudit extension not installed; skipping';
                END IF;
                IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name='pg_stat_statements') THEN
                    EXECUTE 'CREATE EXTENSION IF NOT EXISTS pg_stat_statements';
                ELSE
                    RAISE NOTICE 'pg_stat_statements extension not installed; skipping';
                END IF;
            ELSE
                RAISE NOTICE 'Not superuser; skipping optional extensions (pgaudit, pg_stat_statements)';
            END IF;
        END$$;
        """
    )

    # Row-Level Security on wallet
    op.execute("ALTER TABLE wallet ENABLE ROW LEVEL SECURITY;")
    op.execute(
        """
        CREATE POLICY wallet_owner_isolation ON wallet
        USING (owner_user_id::text = nullif(current_setting('app.current_user_id', true), '') )
        WITH CHECK (owner_user_id::text = nullif(current_setting('app.current_user_id', true), '') );
        """
    )

    # Ledger tables for double-entry invariant
    op.create_table(
        'ledger_account',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('name', sa.Text, nullable=False, unique=True),
    )
    op.create_table(
        'ledger_entry',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('wallet_id', sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('account_id', sa.Integer, sa.ForeignKey('ledger_account.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('amount', sa.Numeric(18, 2), nullable=False),
        sa.Column('direction', sa.Text, nullable=False),  # 'debit'|'credit'
        sa.Column('txn_id', sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )

    op.execute("ALTER TABLE ledger_entry ADD CONSTRAINT chk_direction CHECK (direction IN ('debit','credit'));")
    op.execute("ALTER TABLE ledger_entry ADD CONSTRAINT chk_amount_nonzero CHECK (amount <> 0);")

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_double_entry() RETURNS trigger AS $$
        DECLARE
            s numeric;
        BEGIN
            SELECT COALESCE(SUM(CASE WHEN direction='debit' THEN amount ELSE -amount END), 0)
              INTO s FROM ledger_entry WHERE txn_id = NEW.txn_id;
            IF s <> 0 THEN
                RAISE EXCEPTION 'Double-entry violation for txn %', NEW.txn_id USING ERRCODE = '23514';
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER ledger_double_entry_check
        AFTER INSERT OR UPDATE OR DELETE ON ledger_entry
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION enforce_double_entry();
        """
    )


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS ledger_double_entry_check ON ledger_entry;")
    op.execute("DROP FUNCTION IF EXISTS enforce_double_entry();")
    op.drop_table('ledger_entry')
    op.drop_table('ledger_account')
    op.execute("DROP POLICY IF EXISTS wallet_owner_isolation ON wallet;")
    op.execute("ALTER TABLE wallet DISABLE ROW LEVEL SECURITY;")
    # extensions left in place
