"""create app_user and wallet

Revision ID: a8643cc88798
Revises: 
Create Date: 2025-09-01 01:15:33.862023

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001_app_user_wallet'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # enable citext (safe if already present)
    op.execute("CREATE EXTENSION IF NOT EXISTS citext;")

    op.create_table(
        "app_user",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_app_user_email", "app_user", ["email"], unique=True)

    op.create_table(
        "wallet",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("app_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.Text(), nullable=False, server_default=sa.text("'customer'")),
        sa.Column("currency", sa.Text(), nullable=False, server_default=sa.text("'SGD'")),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'active'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_wallet_owner", "wallet", ["owner_user_id"])
    op.create_unique_constraint("uq_wallet_owner_type", "wallet", ["owner_user_id", "type"])

def downgrade():
    op.drop_constraint("uq_wallet_owner_type", "wallet", type_="unique")
    op.drop_index("ix_wallet_owner", table_name="wallet")
    op.drop_table("wallet")

    op.drop_index("ix_app_user_email", table_name="app_user")
    op.drop_table("app_user")
