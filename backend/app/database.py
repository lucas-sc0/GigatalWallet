import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# load .env file
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://admin:123@localhost:5432/gigatal_db")

# Enforce TLS to Postgres in production by appending sslmode/sslrootcert if requested via env.
# Server-side must still be configured with ssl=on and ssl_min_protocol_version >= TLSv1.2.
require_tls = os.getenv("DB_REQUIRE_TLS", "false").lower() in ("1", "true", "yes")
sslrootcert = os.getenv("DB_SSLROOTCERT")  # optional path to CA cert
if require_tls and "sslmode=" not in DATABASE_URL:
    sep = "&" if "?" in DATABASE_URL else "?"
    DATABASE_URL = f"{DATABASE_URL}{sep}sslmode=require"
if sslrootcert and "sslrootcert=" not in DATABASE_URL:
    sep = "&" if "?" in DATABASE_URL else "?"
    DATABASE_URL = f"{DATABASE_URL}{sep}sslrootcert={sslrootcert}"

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
