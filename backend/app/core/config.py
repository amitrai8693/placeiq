import os
from functools import lru_cache
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings


def _default_ml_model_dir() -> str:
    packaged = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml_artifacts"))
    if os.path.isdir(packaged):
        return packaged
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml", "artifacts"))


def _default_upload_dir() -> str:
    if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
        return "/tmp/placeiq_uploads"
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads"))


class Settings(BaseSettings):
    APP_NAME: str = "PlaceIQ"
    ENV: str = ""
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///./placeiq.db"

    JWT_SECRET: str = ""
    JWT_SECRET_KEY: str = "placeiq-dev-secret-key-change-in-production-64-chars-minimum"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES: int = 10
    ADMIN_IDLE_TIMEOUT_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    NAME_HASH_SALT: str = "placeiq-mca-fy-name-salt-change-in-production"
    SEED_DEMO_DATA: bool = False

    # Email & Auth Policy
    EMAIL_MODE: str = "console"  # console | resend | brevo
    RESEND_API_KEY: str = ""
    BREVO_API_KEY: str = ""
    EMAIL_FROM: str = "PlaceIQ <onboarding@resend.dev>"
    OTP_HMAC_SECRET: str = "placeiq-dev-otp-hmac-secret-change-in-production-64"
    ALLOWED_EMAIL_DOMAINS: str = "gmail.com"
    OTP_EXPIRY_MINUTES: int = 5
    ADMIN_OTP_EXPIRY_MINUTES: int = 3
    ADMIN_2FA: bool = True
    MAX_ADMINS: int = 3
    ROSTER_ACTIVATION_OTP: bool = True
    TRUSTED_DEVICE_DAYS: int = 30

    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,https://placeiq86.vercel.app"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3-flash-preview"
    GEMINI_LIVE_MODEL: str = "gemini-3.1-flash-live-preview"
    GEMINI_MAX_OUTPUT_TOKENS: int = 2048
    GEMINI_VOICE_MAX_SESSION_SECONDS: int = 600

    ML_MODEL_DIR: str = _default_ml_model_dir()
    UPLOAD_DIR: str = _default_upload_dir()

    @property
    def effective_database_url(self) -> str:
        raw = (self.DATABASE_URL or "").strip()
        if not raw or raw == "sqlite:///./placeiq.db":
            env_pg = (
                os.environ.get("DATABASE_URL")
                or os.environ.get("DATABASE_URL_POOLED")
                or os.environ.get("POSTGRES_URL")
                or ""
            ).strip()
            if env_pg:
                raw = env_pg
            elif os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
                raw = "sqlite:////tmp/placeiq.db"
        if raw.startswith("postgres://"):
            raw = "postgresql://" + raw[len("postgres://"):]
        return raw

    @property
    def effective_env(self) -> str:
        return (self.ENV or self.ENVIRONMENT or "development").strip().lower()

    @property
    def is_production(self) -> bool:
        return self.effective_env == "production"

    @property
    def jwt_secret(self) -> str:
        return (self.JWT_SECRET or self.JWT_SECRET_KEY).strip()

    @property
    def allowed_email_domains_list(self) -> List[str]:
        return [d.strip().lower() for d in self.ALLOWED_EMAIL_DOMAINS.split(",") if d.strip()]

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def _validate_security_constraints(self) -> "Settings":
        mode = (self.EMAIL_MODE or "console").strip().lower()
        if mode not in ("console", "resend", "brevo"):
            raise ValueError("EMAIL_MODE must be one of: console, resend, brevo")
        if self.is_production and mode == "console":
            raise ValueError("EMAIL_MODE='console' is forbidden when ENV=production")
        return self

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
