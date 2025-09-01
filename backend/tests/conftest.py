# backend/tests/conftest.py
import os, uuid, pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from configparser import ConfigParser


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
    ini_path = os.path.join(os.path.dirname(__file__), "..", "alembic.ini")
    cfg = Config(ini_path)  # <-- no config_parser here
    # no % in the URL, so ConfigParser won't choke
    cfg.set_main_option("sqlalchemy.url", DB_URL + f"?options=-csearch_path={SCHEMA},public")
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session", autouse=True)
def bootstrap_schema():
    # 1) create schema & set search_path
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS citext;"))
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}";'))
        conn.execute(text(f'SET search_path TO "{SCHEMA}", public'))
    # 2) apply migrations into the temp schema
    _run_migrations_for_schema()
    # hand control to tests
    yield
    # 3) drop schema and everything inside
    with engine.begin() as conn:
        conn.execute(text(f'DROP SCHEMA IF EXISTS "{SCHEMA}" CASCADE;'))

def override_get_db():
    db = TestingSessionLocal()
    # ensure every session uses our schema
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
        conn.execute(text(f'TRUNCATE TABLE "{SCHEMA}".wallet, "{SCHEMA}".app_user RESTART IDENTITY CASCADE;'))
    yield


@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    db.execute(text(f'SET search_path TO "{SCHEMA}", public'))
    try:
        yield db
    finally:
        db.close()
