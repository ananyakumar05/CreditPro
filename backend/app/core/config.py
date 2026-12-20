from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    APP_NAME: str = "CreditPro API"
    APP_ENV: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = ""
    TEST_DATABASE_URL: str = ""
    CORS_ORIGINS: List[str] = ["http://localhost:5173"]
    PRIVATE_UPLOAD_DIR: Path = Path("./private_uploads")
    # Comma-separated Fernet keys. The first key encrypts new files; every key is
    # tried for decryption, which allows rotating to a new key. Never commit these.
    DOCUMENT_ENCRYPTION_KEYS: str = ""
    MAX_DOCUMENT_BYTES: int = 5 * 1024 * 1024
    MAX_DOCUMENTS_PER_EVIDENCE: int = 3

    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    COOKIE_SECURE: bool = False
    ACCESS_COOKIE_NAME: str = "creditpro_access_token"
    CSRF_COOKIE_NAME: str = "creditpro_csrf_token"

    LOGIN_MAX_FAILED_ATTEMPTS: int = 5
    LOGIN_MAX_FAILED_ATTEMPTS_PER_IP: int = 20
    LOGIN_THROTTLE_WINDOW_SECONDS: int = 900

    DEV_ADMIN_EMAIL: str = ""
    DEV_ADMIN_PASSWORD: str = ""
    DEV_ADMIN_FULL_NAME: str = "CreditPro Administrator"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
