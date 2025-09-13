"""
Convert app_user.phone to pgcrypto-encrypted storage (bytea)

Revision ID: 0003_encrypt_phone_column
Revises: 0002b_sec_legacy
Create Date: 2025-09-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003_encrypt_phone_column'
down_revision: Union[str, Sequence[str], None] = '0002b_sec_legacy'
branch_labels = None
depends_on = None


def upgrade():
    # change column type to bytea (encrypted storage). Convert existing text with convert_to()
    op.execute("ALTER TABLE app_user ALTER COLUMN phone TYPE bytea USING CASE WHEN phone IS NULL OR phone='' THEN NULL ELSE convert_to(phone,'UTF8') END;")


def downgrade():
    op.execute("ALTER TABLE app_user ALTER COLUMN phone TYPE text;")
