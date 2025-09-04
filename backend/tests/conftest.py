# backend/tests/conftest.py
import os, pytest, psycopg
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from alembic.config import Config
from alembic import command
from dotenv import load_dotenv
from urllib.parse import urlparse
from app.models import Base

# Load test environment
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env.test")
TEST_DATABASE_URL = os.environ["DATABASE_URL"]

def create_test_db():
    # Parse SQLAlchemy-style URL
    parsed = urlparse(TEST_DATABASE_URL)
    user = parsed.username
    password = parsed.password
    host = parsed.hostname
    port = parsed.port or 5432
    test_db = parsed.path.lstrip("/")

    admin_url = f"postgresql://{user}:{password}@{host}:{port}/postgres"

    with psycopg.connect(admin_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_db,))
            exists = cur.fetchone()
            if not exists:
                cur.execute(f'CREATE DATABASE "{test_db}" OWNER "{user}";')
                print(f"[✅] Created test database: {test_db}")
            else:
                print(f"[ℹ️] Test database already exists: {test_db}")

# SQLAlchemy setup for test
engine = create_engine(TEST_DATABASE_URL, future=True)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    # Create test DB and run migrations
    create_test_db()

    alembic_cfg = Config(str(BASE_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(alembic_cfg, "head")

    yield  # Run the tests

    # 🔻 Wipe the DB after all tests
    with engine.connect() as conn:
        trans = conn.begin()
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f'TRUNCATE TABLE "{table.name}" RESTART IDENTITY CASCADE;'))
        trans.commit()


@pytest.fixture()
def db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()

@pytest.fixture()
def override_get_db(db):
    def _get_db():
        yield db
    return _get_db
