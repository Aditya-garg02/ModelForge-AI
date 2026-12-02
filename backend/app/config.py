from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MF_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./data/modelforge.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = Field(8, ge=1, le=32)
    max_rows: int = Field(20_000, ge=200, le=250_000)
    max_columns: int = Field(100, ge=5, le=300)
    allow_guest: bool = True
    profile: str = "demo"
    mlflow_uri: str = ""
    broker_url: str = ""
    seed_demo: bool = True
    max_jobs: int = Field(4, ge=1, le=12)


@lru_cache
def settings() -> Settings:
    return Settings()
