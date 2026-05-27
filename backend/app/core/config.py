"""Centralized application settings loaded from .env.

Pattern: read once at import, expose as `settings` singleton.
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # ----- App -----
    PROJECT_NAME: str = "Nutrition Platform"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # ----- Database -----
    # asyncpg URL for runtime, sync URL for Alembic
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@postgres:5432/nutrition"
    )

    @property
    def DATABASE_URL_SYNC(self) -> str:
        """Alembic doesn't support asyncpg directly - convert to psycopg2."""
        return self.DATABASE_URL.replace("+asyncpg", "+psycopg2")

    # ----- Auth -----
    SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ----- CORS -----
    CORS_ORIGINS: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    # ----- Kafka (Layer 2D) -----
    KAFKA_BOOTSTRAP_SERVERS: str = "kafka:29092"
    CDC_ENABLED: bool = True
    ZOOKEEPER_HOST: str = "zookeeper"
    ZOOKEEPER_PORT: int = 2181
    KAFKA_UI_URL: str = "http://kafka-ui:8080"
    PGADMIN_URL: str = "http://pgadmin:80"

    # ----- ML Worker (Layer 2B) -----
    ML_WORKER_URL: str = "http://ml-worker:8001"

    # ----- Debezium (Layer 2D) -----
    DEBEZIUM_URL: str = "http://debezium:8083"
    DEBEZIUM_AUTO_REGISTER: bool = True
    DEBEZIUM_CONNECTOR_NAME: str = "nutrition-postgres-connector"
    DEBEZIUM_DATABASE_HOST: str = "postgres"
    DEBEZIUM_DATABASE_PORT: int = 5432
    DEBEZIUM_DATABASE_USER: str = "debezium"
    DEBEZIUM_DATABASE_PASSWORD: str = "debezium"
    DEBEZIUM_DATABASE_DBNAME: str = "nutrition"
    DEBEZIUM_TOPIC_PREFIX: str = "nutrition"
    DEBEZIUM_PUBLICATION_NAME: str = "nutrition_cdc"
    DEBEZIUM_SLOT_NAME: str = "nutrition_slot"

    # ----- Gemini (used by ml-worker for recipe suggestions only) -----
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # ----- External AI services -----
    DIETITIAN_AI_URL: str = "https://huydzhihi-ai-dietitian-system.hf.space"
    FOOD_VISION_URL: str = "https://huydzhihi-ai-nutritionist-free.hf.space"

    # ----- ML Worker admin -----
    ML_ADMIN_TOKEN: str = "change-me-ml-admin-token"

    # ----- Email / SMTP (Forgot password) -----
    SMTP_HOST: str = ""
    SMTP_PORT: int = 465
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = ""

    # ----- Google OAuth -----
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"
    FRONTEND_URL: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
