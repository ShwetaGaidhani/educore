"""Application settings loaded from environment variables via Pydantic Settings."""

import os
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_mysql_url(url: str) -> str:
    """Ensure standard mysql:// URLs use the PyMySQL driver."""
    cleaned = url.strip()
    if cleaned.startswith("mysql://"):
        return "mysql+pymysql://" + cleaned[len("mysql://"):]
    return cleaned


class Settings(BaseSettings):
    """Typed application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "EduCore - Student and Course Management System"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = Field(
        default="mysql+pymysql://educore_user:change_me@localhost:3306/educore_db?charset=utf8mb4"
    )
    TEST_DATABASE_URL: str = Field(default="sqlite:///./educore_test.db")

    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_ECHO: bool = False

    JWT_SECRET_KEY: str = Field(
        default="dev-only-insecure-fallback-key-replace-in-production-32chars",
        min_length=32,
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=1, le=10080)

    SEED_DEFAULT_ADMIN: bool = False
    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_EMAIL: str = "admin@educore.example.com"
    DEFAULT_ADMIN_PASSWORD: str = "ChangeMeAdmin123!"

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8000"

    @field_validator("DATABASE_URL", "TEST_DATABASE_URL")
    @classmethod
    def normalize_database_urls(cls, v: str) -> str:
        return normalize_mysql_url(v)

    @model_validator(mode="after")
    def fallback_to_paas_mysql_url(self) -> "Settings":
        """Support Railway/PaaS MYSQL_URL when DATABASE_URL is not explicitly set."""
        if "DATABASE_URL" not in os.environ:
            paas_url = os.getenv("MYSQL_URL") or os.getenv("MYSQL_PUBLIC_URL")
            if paas_url:
                self.DATABASE_URL = normalize_mysql_url(paas_url)
        return self

    @field_validator("CORS_ORIGINS")
    @classmethod
    def validate_cors(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origins_list(self) -> List[str]:
        if not self.CORS_ORIGINS:
            return []
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
