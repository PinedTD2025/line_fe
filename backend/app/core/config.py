"""Application settings loaded from env / .env.

Spec ref: Architecture §9.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["dev", "staging", "prod"] = Field(default="dev")
    database_url: str = Field(default="sqlite:///./app.db")
    log_level: str = Field(default="INFO")

    liff_channel_id: str = Field(default="")
    liff_verify_mode: Literal["remote", "jwks"] = Field(default="remote")

    storage_backend: Literal["noop", "gcs"] = Field(default="noop")
    storage_signed_url_ttl_seconds: int = Field(default=600)
    storage_sink_secret: str = Field(default="")

    gcs_bucket: str = Field(default="")
    gcs_signer_sa_json: str = Field(default="")

    allowed_origins: str = Field(default="http://localhost:5273")

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
