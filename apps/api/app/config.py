"""App settings, read from environment variables / the repo-root .env file.

Why pydantic-settings: one typed object holds all config, it fails loudly at
startup if something required is missing, and nothing secret lives in code.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str
    app_name: str = "Limen API"
    # Dev default: any localhost / 127.0.0.1 port. Tighten to the real domain when deployed.
    cors_origin_regex: str = r"http://(localhost|127\.0\.0\.1)(:\d+)?"


settings = Settings()
