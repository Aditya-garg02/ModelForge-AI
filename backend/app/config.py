from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MF_", env_file=".env", extra="ignore", hide_input_in_errors=True)

    database_url: str = "sqlite:///./data/modelforge.db"
    require_postgres_tls: bool = False
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = Field(8, ge=1, le=32)
    max_rows: int = Field(20_000, ge=200, le=250_000)
    max_columns: int = Field(100, ge=5, le=300)
    max_dataset_storage_mb: int = Field(128, ge=4, le=2048)
    max_artifact_storage_mb: int = Field(64, ge=24, le=2048)
    max_prediction_rows_per_minute: int = Field(2000, ge=100, le=10_000)
    max_active_requests: int = Field(32, ge=4, le=100)
    allow_guest: bool = True
    profile: str = "demo"
    mlflow_uri: str = ""
    broker_url: str = ""
    seed_demo: bool = True
    demo_bundle: str = ""
    max_jobs: int = Field(4, ge=1, le=12)
    retention_interval_seconds: int = Field(3600, ge=60, le=86400)
    automatic_retention: bool = True

    @model_validator(mode="after")
    def validate_public_origins(self):
        from urllib.parse import urlsplit

        if not self.require_postgres_tls:
            return self
        origins = [origin.strip() for origin in self.cors_origins.split(",")]
        for origin in origins:
            parsed = urlsplit(origin)
            if (parsed.scheme != "https" or not parsed.hostname or "*" in origin or parsed.username
                    or parsed.path or parsed.query or parsed.fragment or parsed.hostname in {"localhost", "127.0.0.1", "::1"}):
                raise ValueError("Production CORS origins must be exact HTTPS origins without a trailing slash.")
        return self


@lru_cache
def settings() -> Settings:
    return Settings()
