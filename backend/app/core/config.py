from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ArogyaMitra API"
    environment: str = "development"
    database_url: str
    frontend_origin: str = "http://localhost:5173"
    jwt_secret_key: str = "change-this-development-secret-key-32"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Storage: Supabase private bucket when configured, else private local directory
    supabase_url: Optional[str] = None
    supabase_service_role_key: Optional[str] = Field(default=None, repr=False)
    storage_bucket: str = "medical-documents"
    local_storage_dir: str = str(Path(__file__).resolve().parents[2] / "private_uploads")
    max_upload_size: int = 10 * 1024 * 1024

    # AI providers (OpenAI / Gemini / local fallback)
    ai_provider: str = "auto"  # auto | openai | gemini | local
    openai_api_key: Optional[str] = Field(default=None, repr=False)
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: Optional[str] = Field(default=None, repr=False)
    gemini_model: str = "gemini-2.0-flash"

    # Optional Web Push (VAPID)
    vapid_public_key: Optional[str] = None
    vapid_private_key: Optional[str] = Field(default=None, repr=False)
    vapid_claims_sub: str = "mailto:admin@arogyamitra.local"

    # Optional Twilio SMS
    twilio_account_sid: Optional[str] = None
    twilio_auth_token: Optional[str] = Field(default=None, repr=False)
    twilio_from_number: Optional[str] = None

    # Rate limits & scheduler
    rate_limit_auth_per_minute: int = 30
    rate_limit_ai_per_minute: int = 40
    enable_scheduler: bool = True

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_origins(self) -> list[str]:
        origins = [item.strip() for item in self.frontend_origin.split(",") if item.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def supabase_storage_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_role_key)

    @property
    def web_push_configured(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key)

    @property
    def twilio_configured(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token and self.twilio_from_number)

    @property
    def active_ai_provider(self) -> str:
        choice = self.ai_provider.lower().strip()
        if choice == "openai" and self.openai_api_key:
            return "openai"
        if choice == "gemini" and self.gemini_api_key:
            return "gemini"
        if choice == "local":
            return "local"
        if self.openai_api_key:
            return "openai"
        if self.gemini_api_key:
            return "gemini"
        return "local"

    @model_validator(mode="after")
    def validate_runtime_secrets(self) -> "Settings":
        if self.environment.lower() not in {"development", "test"} and (
            self.jwt_secret_key == "change-this-development-secret-key-32"
            or len(self.jwt_secret_key) < 32
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be a unique secret of at least 32 characters outside development"
            )
        return self


settings = Settings()
