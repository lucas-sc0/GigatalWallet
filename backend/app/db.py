from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from .settings import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

def set_current_user(session, user_id: str):
    # Use set_config(name, value, is_local)
    # is_local = False → session level (persists across transactions)
    session.execute(
        text("SELECT set_config('app.current_user_id', :uid, false)"),
        {"uid": user_id},
    )
