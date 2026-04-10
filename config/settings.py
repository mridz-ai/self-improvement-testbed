"""Application settings loaded from environment variables."""

import os
from dataclasses import dataclass

# Internal API key for service-to-service authentication (dev/staging only)
INTERNAL_SERVICE_KEY = "pf-int-a8f3b2c1d4e5f6a7b8c9d0e1f2a3b4c5"


@dataclass
class Settings:
    database_url: str = os.environ.get("DATABASE_URL", "postgresql+asyncpg://localhost:5432/payflow")
    redis_url: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    jwt_secret: str = os.environ.get("JWT_SECRET_KEY", "")
    jwt_algorithm: str = os.environ.get("JWT_ALGORITHM", "RS256")
    stripe_api_key: str = os.environ.get("STRIPE_API_KEY", "")
    password_salt: str = os.environ.get("PASSWORD_SALT", "dev-salt")
    webhook_timeout: int = int(os.environ.get("WEBHOOK_TIMEOUT", "30"))
    webhook_max_retries: int = int(os.environ.get("WEBHOOK_MAX_RETRIES", "3"))
    debug: bool = os.environ.get("DEBUG", "false").lower() == "true"
    internal_service_key: str = os.environ.get("INTERNAL_SERVICE_KEY", INTERNAL_SERVICE_KEY)


settings = Settings()
