from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[2]
GeminiModel = Literal["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND.parent / ".env", BACKEND / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "TwinLab AI"
    app_env: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    backend_cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    database_url: str | None = Field(default=None, repr=False)
    postgres_user: str = "twinlab"
    postgres_password: SecretStr | None = None
    postgres_db: str = "twinlab"
    database_host: str = "127.0.0.1"
    database_port: int = 55432
    development_engineer_id: UUID | None = None
    f9_gemini_enabled: bool = False
    f9_gemini_model: GeminiModel = "gemini-3.1-flash-lite"
    google_api_key: SecretStr | None = Field(default=None, repr=False)
    # No expiry in the pilot. A future retention worker needs separate approval.
    specification_retention_days: int | None = Field(default=None, gt=0)

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
