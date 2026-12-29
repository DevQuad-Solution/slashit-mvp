from functools import lru_cache
from typing import List

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_INSECURE_JWT_SECRET = "dev-insecure-secret-key-change-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SlashIt API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./slashit_dev.db"

    JWT_SECRET_KEY: str = DEFAULT_INSECURE_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    STORAGE_BACKEND: str = "local"
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 5

    # Payment configuration (all optional/configurable, never hardcoded in frontend)
    PAYMENT_PROVIDER: str = "manual_transfer"
    BANK_NAME: str = ""
    BANK_ACCOUNT_NAME: str = ""
    BANK_ACCOUNT_NUMBER: str = ""
    PAYSTACK_SECRET_KEY: str = ""

    # Optional admin bootstrap
    INITIAL_ADMIN_EMAIL: str = ""
    INITIAL_ADMIN_PASSWORD: str = ""
    INITIAL_ADMIN_NAME: str = "SlashIt Administrator"
    INITIAL_ADMIN_PHONE: str = ""

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.ENVIRONMENT.strip().lower() == "production":
            key = (self.JWT_SECRET_KEY or "").strip()
            if (
                not key
                or key == DEFAULT_INSECURE_JWT_SECRET
                or key.startswith("replace-with-")
                or key.startswith("dev-only-")
                or len(key) < 32
            ):
                raise ValueError(
                    "Production startup blocked: JWT_SECRET_KEY must be set to a strong random secret "
                    "of at least 32 characters."
                )
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

