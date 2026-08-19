"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Platform DB ---
    database_url: str = Field(..., alias="DATABASE_URL")

    # --- Coolify ---
    coolify_base_url: str = Field(..., alias="COOLIFY_BASE_URL")
    coolify_api_token: str = Field(..., alias="COOLIFY_API_TOKEN")
    coolify_server_uuid: str = Field(..., alias="COOLIFY_SERVER_UUID")

    # --- Domain ---
    root_domain: str = Field("cloud.itsyahya.me", alias="ROOT_DOMAIN")
    autogenerate_domain: bool = Field(True, alias="AUTOGENERATE_DOMAIN")

    # --- Private registry ---
    registry_host: str = Field(..., alias="REGISTRY_HOST")
    registry_user: str = Field(..., alias="REGISTRY_USER")
    registry_password: str = Field(..., alias="REGISTRY_PASSWORD")

    # --- Google OAuth ---
    google_client_id: str = Field(..., alias="GOOGLE_CLIENT_ID")

    # --- Session JWT ---
    jwt_secret: str = Field(..., alias="JWT_SECRET")
    jwt_algorithm: str = Field("HS256", alias="JWT_ALGORITHM")
    session_ttl_hours: int = Field(24, alias="SESSION_TTL_HOURS")

    # --- Limits ---
    max_resources_per_user: int = Field(10, alias="MAX_RESOURCES_PER_USER")
    max_zip_upload_mb: int = Field(200, alias="MAX_ZIP_UPLOAD_MB")
    max_zip_uncompressed_mb: int = Field(500, alias="MAX_ZIP_UNCOMPRESSED_MB")
    max_zip_entries: int = Field(20000, alias="MAX_ZIP_ENTRIES")

    # --- CORS ---
    cors_origins: List[str] = Field(default_factory=lambda: ["http://localhost:5173"], alias="CORS_ORIGINS")

    # --- Docker (for zip-build feature) ---
    docker_host: str = Field("", alias="DOCKER_HOST")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, v):
        if isinstance(v, str):
            # Accept either a JSON array or a comma-separated list.
            v = v.strip()
            if v.startswith("["):
                import json
                return json.loads(v)
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def coolify_api_base(self) -> str:
        return f"{self.coolify_base_url.rstrip('/')}/api/v1"

    @property
    def session_ttl_seconds(self) -> int:
        return self.session_ttl_hours * 3600


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
