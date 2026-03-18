"""
Configuration centrale — chargée depuis .env via Pydantic Settings
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────
    APP_ENV: str = Field(default="development")
    APP_SECRET_KEY: str = Field(default="change-me")
    APP_DEBUG: bool = Field(default=False)
    APP_PORT: int = Field(default=8000)
    ALLOWED_ORIGINS: List[str] = Field(default=["http://localhost:3000"])
    ALLOWED_HOSTS: List[str] = Field(default=["*"])

    # ── Database ──────────────────────────────────────────
    DATABASE_URL: str = Field(default="postgresql://masi_user:masi_pass@localhost:5432/masi_db")
    REDIS_URL: str = Field(default="redis://localhost:6379/0")

    # ── Auth ──────────────────────────────────────────────
    JWT_SECRET_KEY: str = Field(default="change-me-secret")
    JWT_ALGORITHM: str = Field(default="HS256")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30)
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7)

    # ── Encryption ────────────────────────────────────────
    # Clé AES-256 encodée en base64url (32 octets).
    # Générer avec :
    #   python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
    FIELD_ENCRYPTION_KEY: str = Field(
        default="",
        description="Clé AES-256 base64url pour le chiffrement des champs sensibles",
    )

    # ── Telegram ──────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: str = Field(default="")
    TELEGRAM_CHAT_ID: str = Field(default="")

    # ── Cost Guardian ─────────────────────────────────────
    COST_DAILY_WARN: float = Field(default=5.00)
    COST_DAILY_STOP: float = Field(default=10.00)
    COST_MONTHLY_CAP: float = Field(default=100.00)
    COST_API_CALLS_PER_HOUR: int = Field(default=1000)
    COST_API_CALLS_PER_DAY: int = Field(default=10000)

    # ── Monitoring ────────────────────────────────────────
    SENTRY_DSN: str = Field(default="")

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
