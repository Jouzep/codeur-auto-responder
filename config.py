"""Configuration loader from .env file."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    codeur_session_cookie: str
    discord_webhook_url: str
    discord_user_id: str
    openai_api_key: str
    min_budget: int
    accept_under_500: bool
    accept_quote_request: bool
    check_interval_seconds: int
    rss_url: str = "https://www.codeur.com/projects?format=rss"
    db_path: str = "codeur_projects.db"


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in ("true", "1", "yes")


def load_config(env_path: str | None = None) -> Config:
    """Load configuration from .env file and environment variables."""
    load_dotenv(env_path or ".env")

    return Config(
        codeur_session_cookie=os.getenv("CODEUR_SESSION_COOKIE", ""),
        discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL", ""),
        discord_user_id=os.getenv("DISCORD_USER_ID", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        min_budget=int(os.getenv("MIN_BUDGET", "200")),
        accept_under_500=_parse_bool(os.getenv("ACCEPT_UNDER_500", "true")),
        accept_quote_request=_parse_bool(os.getenv("ACCEPT_QUOTE_REQUEST", "true")),
        check_interval_seconds=int(os.getenv("CHECK_INTERVAL_SECONDS", "30")),
        db_path=os.getenv("DB_PATH", "codeur_projects.db"),
    )
