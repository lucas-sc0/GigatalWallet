from pydantic import BaseModel
import os


def _env_bool(var_name: str, default: bool) -> bool:
    value = os.getenv(var_name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


class Settings(BaseModel):
    database_url: str = os.getenv("DATABASE_URL", "postgresql+psycopg://wallet:walletpass@localhost:5432/walletdb")
    keycloak_issuer: str = os.getenv("KEYCLOAK_ISSUER", "http://localhost:8080/realms/wallet-realm")
    keycloak_audience: str = os.getenv("KEYCLOAK_AUDIENCE", "account")
    keycloak_allowed_issuers: str | None = os.getenv("KEYCLOAK_ALLOWED_ISSUERS")
    security_mode_default: bool = _env_bool("SECURITY_MODE", True)


settings = Settings()
