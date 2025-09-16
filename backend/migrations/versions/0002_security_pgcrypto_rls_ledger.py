"""
Legacy no-op migration to supersede the original long-named security revision.

Replaced by `0002_sec_pgcrypto_rls`. Short revision ID used to satisfy VARCHAR(32) limit.
This exists only to linearize history: 0001 -> 0002_sec_pgcrypto_rls -> 0002b_sec_legacy -> 0003.

Revision ID: 0002b_sec_legacy
Revises: 0002_sec_pgcrypto_rls
Create Date: 2025-09-10
"""
from typing import Sequence, Union

revision: str = '0002b_sec_legacy'
down_revision: Union[str, Sequence[str], None] = '0002_sec_pgcrypto_rls'
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
