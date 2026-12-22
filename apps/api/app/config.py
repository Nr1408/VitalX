from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def database_url_from_environment() -> str:
    return os.getenv(
        "VITALX_DATABASE_URL", f"sqlite:///{(BASE_DIR / 'vitalx.db').as_posix()}"
    ).strip()


@dataclass(frozen=True)
class Settings:
    serverless: bool = os.getenv("VERCEL") == "1" or os.getenv("VITALX_SERVERLESS") == "1"
    database_url: str = field(default_factory=database_url_from_environment)
    cors_origins: list[str] = field(
        default_factory=lambda: [
            origin.strip()
            for origin in os.getenv(
                "VITALX_CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
            ).split(",")
            if origin.strip()
        ]
    )
    hevy_api_key: str = os.getenv("HEVY_API_KEY", "")
    strava_client_id: str = os.getenv("STRAVA_CLIENT_ID", "")
    strava_client_secret: str = os.getenv("STRAVA_CLIENT_SECRET", "")
    strava_redirect_uri: str = os.getenv(
        "STRAVA_REDIRECT_URI",
        "http://localhost:8000/api/v1/connectors/strava/callback",
    )
    ai_provider: str = os.getenv("AI_PROVIDER", "builtin")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1")
    mobile_sync_token: str = os.getenv("VITALX_MOBILE_SYNC_TOKEN", "vitalx-local-sync")


settings = Settings()
