"""Application configuration loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """All settings are loaded from env vars (or .env file)."""

    # Devin API
    devin_api_key: str = ""
    devin_org_id: str = ""
    devin_api_base: str = "https://api.devin.ai"

    # GitHub
    github_token: str = ""
    github_repo: str = "naman92/superset"
    github_webhook_secret: str = ""

    # App
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"

    # Polling
    poll_interval_seconds: int = 30
    max_poll_duration_seconds: int = 3600

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
