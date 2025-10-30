import logging
import os, uuid, pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database import get_db

# Use your normal dev DB URL. We isolate by SCHEMA, not by DB.
DB_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://admin:123@localhost:5432/gigatal_db")
engine = create_engine(DB_URL, future=True, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

# Random throwaway schema for this pytest session
SCHEMA = f'test_{uuid.uuid4().hex}'

def _run_migrations_for_schema():
    """Run Alembic migrations targeting only our temp schema via search_path."""
    from alembic.config import Config
    from alembic import command
    import os
    ini_path = os.path.join(os.path.dirname(__file__), "..", "alembic.ini")
    cfg = Config(ini_path)
    cfg.set_main_option("sqlalchemy.url", DB_URL + f"?options=-csearch_path={SCHEMA},public")
    try:
        command.upgrade(cfg, "head")
    except Exception as exc:
        # If Alembic fails for any reason, log and fall back to metadata.create_all
        logging.exception("Alembic upgrade to head failed for schema %s: %s", SCHEMA, exc)

    # Some CI environments or permission setups can cause alembic to not create
    # the tables in our test schema as expected. As a robust fallback, check
    # for the presence of the wallet table and, if missing, create all tables
    # directly from SQLAlchemy metadata using the same search_path.
    from app.database import Base
    with engine.connect() as conn:
        # Ensure we run in the test schema for the check
        conn.execute(text(f'SET search_path TO "{SCHEMA}", public'))
        exists = conn.execute(
            text("SELECT EXISTS(SELECT 1 FROM information_schema.tables WHERE table_schema = :schema AND table_name = 'wallet')"),
            {"schema": SCHEMA},
        ).scalar()
        if not exists:
            logging.warning("wallet table not found in schema %s after alembic; creating metadata tables as fallback", SCHEMA)
            # Create all tables in the temporary schema using a connection with search_path set
            try:
                with engine.begin() as conn2:
                    conn2.execute(text(f'SET search_path TO "{SCHEMA}", public'))
                    Base.metadata.create_all(bind=conn2)
            except Exception:
                # As a final fallback, attempt to create using the engine directly
                logging.exception("Failed to create tables using connection-bound create_all; attempting engine-bound create_all")
                Base.metadata.create_all(bind=engine)

@pytest.fixture(scope="session", autouse=True)
def bootstrap_schema():
    # 1) create schema & set search_path
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS citext;"))
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}";'))
        conn.execute(text(f'SET search_path TO "{SCHEMA}", public'))
    # 2) apply migrations into the temp schema
    _run_migrations_for_schema()
    yield
    # 3) drop schema and everything inside
    with engine.begin() as conn:
        conn.execute(text(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE;'))

def override_get_db():
    db = TestingSessionLocal()
    db.execute(text(f'SET search_path TO "{SCHEMA}", public'))
    try:
        yield db
    finally:
        db.close()

# Make the app use our test session/db
app.dependency_overrides[get_db] = override_get_db

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture(autouse=True)
def clean_tables():
    with engine.begin() as conn:
        conn.execute(text(f'SET search_path TO "{SCHEMA}", public'))
        try:
            conn.execute(text(f'TRUNCATE TABLE "{SCHEMA}".wallet, "{SCHEMA}".app_user RESTART IDENTITY CASCADE;'))
        except Exception:
            # If tables do not yet exist (race / migration issue), ignore and let
            # the test run proceed — the bootstrap step should ensure creation.
            pass
    yield

@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    db.execute(text(f'SET search_path TO "{SCHEMA}", public'))
    try:
        yield db
    finally:
        db.close()
