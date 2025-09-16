from __future__ import annotations
from fastapi import Depends, Header
from sqlalchemy.orm import Session
from .database import get_db
from .db_security import set_rls_context


async def rls_context_dependency(
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    """Set PostgreSQL GUC app.current_user_id for RLS policies.

    Replace this with your real auth (e.g., from JWT/Keycloak subject).
    """
    # set per-connection since SQLAlchemy may pool connections
    conn = db.connection()
    set_rls_context(conn, x_user_id)
    return True