from pydantic import BaseModel
import os

class Settings(BaseModel):
    database_url: str = os.getenv("DATABASE_URL", "postgresql+psycopg://wallet:walletpass@localhost:5432/walletdb")
    keycloak_issuer: str = os.getenv("KEYCLOAK_ISSUER", "http://localhost:8080/realms/wallet-realm")
    keycloak_audience: str = os.getenv("KEYCLOAK_AUDIENCE", "wallet-backend")

settings = Settings()
