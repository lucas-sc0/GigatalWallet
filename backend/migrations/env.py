# backend/migrations/env.py
from logging.config import fileConfig
from pathlib import Path
import sys, os

from alembic import context
from sqlalchemy import engine_from_config, pool
from dotenv import load_dotenv

# Ensure we can import `app.*`
BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(BACKEND_ROOT))

# Load backend/.env for DATABASE_URL, etc.
load_dotenv(BACKEND_ROOT / ".env")

# Alembic config
config = context.config

# --- IMPORTANT: DO NOT CLOBBER a URL provided by tests (with search_path) ---
current_url = config.get_main_option("sqlalchemy.url")
env_url = os.getenv("DATABASE_URL")
if (not current_url or current_url.strip() == "") and env_url:
    config.set_main_option("sqlalchemy.url", env_url)

# Logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import metadata so autogenerate knows about models
from app.database import Base  # noqa
import app.models  # noqa

target_metadata = Base.metadata

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
