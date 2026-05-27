"""ML Worker settings."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    PROJECT_NAME: str = "Nutrition ML Worker"
    ENVIRONMENT: str = "development"

    # Read-only DB - same as backend but used to read foods table
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@postgres:5432/nutrition"
    )

    # SBERT
    EMBEDDING_MODEL: str = "keepitreal/vietnamese-sbert"

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Training params
    KMEANS_CLUSTERS: int = 8
    NUTRISCORE_HIDDEN_LAYERS: tuple[int, ...] = (128, 64)
    CATEGORY_HIDDEN_LAYERS: tuple[int, ...] = (128,)
    MAX_RAG_FOODS: int = 1000  # cap embedding so local retrain stays responsive

    # Internal admin token to gate /admin/train (set in .env)
    ML_ADMIN_TOKEN: str = Field(default="change-me-ml-admin-token", min_length=8)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
