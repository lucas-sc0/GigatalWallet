from __future__ import annotations
"""
DB/Data-Level security helpers:
- EncryptedText: Column type that transparently encrypts/decrypts using pgcrypto
- set_rls_context: helper to set current user id into a PostgreSQL GUC for RLS policies

Requirements:
- PostgreSQL with pgcrypto extension installed in the database
- A symmetric key supplied via env DB_PGCRYPTO_KEY (or AWS KMS retrieval by your code)
"""
import os
from sqlalchemy.types import TypeDecorator, Text, LargeBinary
from sqlalchemy.sql import func, expression
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import GenericFunction
from sqlalchemy import text
from sqlalchemy.engine import Connection


PGCRYPTO_KEY = os.getenv("DB_PGCRYPTO_KEY", "change-me-dev-only")


class pgp_sym_decrypt(GenericFunction):
    type = Text()
    name = "pgp_sym_decrypt"


class pgp_sym_encrypt(GenericFunction):
    type = Text()
    name = "pgp_sym_encrypt"


class EncryptedText(TypeDecorator):
    """SQLAlchemy type that stores text encrypted using pgcrypto PGP symmetric encryption.

    WARNING: Use a strong key from a secret manager in production.
    """

    # The migrations create the phone column as TEXT; using a LargeBinary
    # implementation caused psycopg to expect bytes when the DB column is
    # actually text, producing "bytes or buffer expected, got <class 'str'>"
    # errors during flush/commit in tests. Use Text() so SQLAlchemy and the
    # DB agree on the type.
    impl = Text
    cache_ok = True

    def bind_expression(self, bindvalue):  # value -> database
        return pgp_sym_encrypt(bindvalue, PGCRYPTO_KEY)

    def column_expression(self, col):  # database -> value
        return pgp_sym_decrypt(col, PGCRYPTO_KEY)


def set_rls_context(conn: Connection, user_uuid: str | None):
    """Set the PostgreSQL custom GUC app.current_user_id used by RLS policies.

    Call this per-request after authenticating user. Pass None to clear.
    """
    if user_uuid:
        conn.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_uuid})
    else:
        conn.execute(text("SELECT set_config('app.current_user_id', '', true)"))