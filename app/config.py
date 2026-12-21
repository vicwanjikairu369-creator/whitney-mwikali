
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application identity
    app_name: str = "ZAPTRUV Automation Tech"
    environment: str = "development"
    debug: bool = False

    # Authentication
    secret_key: str = ""
    algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)

    # Owner / business profile
    owner_name: str = "Mr. Kairu"
    owner_title: str = "Senior Software Engineer and Marketing Agent"
    owner_email: str = "vicwanjikairu369@mail.com"
    owner_phone_local: str = "0703360356"
    owner_phone_intl: str = "254703360356"
    owner_location: str = "Kenya"

    # Optional authentication integrations
    google_client_id: str = ""

    # AI integration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"

    # SMTP
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    notify_email: str = ""

    # Social profiles
    instagram_url: str = "https://www.instagram.com/kairu.victor/"
    linkedin_url: str = ""
    twitter_url: str = ""
    tiktok_url: str = ""
    github_url: str = ""

    # Cloudflare R2
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_endpoint: str = ""
    r2_bucket: str = ""
    r2_public_url: str = ""

    # Database
    database_url: str = "sqlite:///./zaptruv.db"

    # File storage
    upload_dir: str = "uploads"

    # CORS
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000"

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if value and value.lower().startswith("change-me"):
            raise ValueError("SECRET_KEY must be replaced.")
        if value and len(value) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 characters.")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


settings = Settings()


def project_path(value: str) -> Path:
    """Resolve configured relative paths from the project directory."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else BASE_DIR / path
