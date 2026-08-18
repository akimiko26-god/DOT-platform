import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent.parent


def _default_frontend_url() -> str:
    url = os.getenv("RENDER_EXTERNAL_URL", "").strip()
    if url:
        return url.rstrip("/")
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if host:
        return f"https://{host}"
    return "http://localhost:5173"


class Settings(BaseSettings):
    database_url: str = "sqlite:///./dot_local.db"
    persist_dir: str = ""
    secret_key: str = "change-me-in-production-use-long-random-string"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    frontend_url: str = _default_frontend_url()
    api_public_url: str = _default_frontend_url()
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    mail_from: str = "noreply@dot.kz"
    reset_token_expire_hours: int = 24
    admin_email: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    seed_demo: bool = False

    model_config = SettingsConfigDict(
        env_file=str(_BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()


def get_persist_dir() -> Path:
    if settings.persist_dir.strip():
        return Path(settings.persist_dir.strip())
    return _BACKEND_DIR


def get_upload_root() -> Path:
    return get_persist_dir() / "uploads"


def ensure_persist_dirs() -> None:
    root = get_persist_dir()
    root.mkdir(parents=True, exist_ok=True)
    get_upload_root().mkdir(parents=True, exist_ok=True)
    if settings.database_url.startswith("sqlite"):
        db_path = settings.database_url.replace("sqlite:///", "")
        if db_path and not db_path.startswith(":memory"):
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
