from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    app_name: str = "Whitney Mwikali"
    secret_key: str = "change-me-in-production-please-use-a-long-random-string"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 30  # 30 days

    owner_passcode: str = "Chudemama"
    owner_name: str = "Whitney Mwikali"
    owner_email: str = "whitney.mwikali@gmail.com"
    owner_phone_local: str = "0703360356"
    owner_phone_intl: str = "254703360356"
    owner_location: str = "Nairobi, Kenya"
    owner_dob: str = "1998-03-14"

    google_client_id: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_from: str = ""
    notify_email: str = ""
    instagram_url: str = "https://www.instagram.com/Itskarly_m/"
    linkedin_url: str = ""
    twitter_url: str = ""
    tiktok_url: str = ""
    github_url: str = ""
    # --- Cloudflare R2 ---
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_endpoint: str = ""
    r2_bucket: str = ""
    r2_public_url: str = ""
    database_url: str = "sqlite:///./whitney.db"
    upload_dir: str = "uploads"
    cors_origins: str = "*"

settings = Settings()


def project_path(value: str) -> Path:
    """Resolve configured relative paths from the project directory."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else BASE_DIR / path