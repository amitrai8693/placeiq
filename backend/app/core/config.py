import os
from functools import lru_cache
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "PlaceIQ"
    ENVIRONMENT: str = "development"
    ENV: str = ""
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///./placeiq.db"

    JWT_SECRET_KEY: str = "placeiq-dev-secret-key-change-in-production-64-chars-minimum"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    NAME_HASH_SALT: str = "placeiq-mca-fy-name-salt-change-in-production"
    SEED_DEMO_DATA: bool = False

    # Email & OTP
    EMAIL_MODE: str = "console"  # smtp | resend | console
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "PlaceIQ <no-reply@placeiq.edu>"
    OTP_HMAC_SECRET: str = "placeiq-dev-otp-hmac-secret-change-in-production-64"
    OTP_EXPIRY_MINUTES: int = 5
    ROSTER_ACTIVATION_OTP: bool = True
    TRUSTED_DEVICE_DAYS: int = 30

    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,"
        "https://placeiq86.vercel.app"
    )

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    ML_MODEL_DIR: str = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml", "artifacts")
    )
    UPLOAD_DIR: str = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "uploads")
    )

    @property
    def effective_env(self) -> str:
        return (self.ENV or self.ENVIRONMENT or "development").strip().lower()

    @property
    def is_production(self) -> bool:
        return self.effective_env == "production"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def _validate_security_constraints(self) -> "Settings":
        mode = (self.EMAIL_MODE or "console").strip().lower()
        if mode not in ("smtp", "resend", "console"):
            raise ValueError("EMAIL_MODE must be one of: smtp, resend, console")
        if self.is_production and mode == "console":
            raise ValueError("EMAIL_MODE='console' is forbidden when ENV/ENVIRONMENT=production")
        return self

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
