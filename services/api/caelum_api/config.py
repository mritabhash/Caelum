from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.lower() in ("1", "true", "yes")


@dataclass
class Settings:
    env: str = field(default_factory=lambda: os.environ.get("APP_ENV", "development"))
    database_path: str = field(default_factory=lambda: os.environ.get("DATABASE_PATH", str(ROOT / "data" / "caelum.db")))
    secret_key: str = field(default_factory=lambda: os.environ.get("SECRET_KEY") or secrets.token_hex(32))
    public_origin: str = field(default_factory=lambda: os.environ.get("PUBLIC_ORIGIN", "http://localhost:8080"))
    cookie_secure: bool = field(default_factory=lambda: _bool("COOKIE_SECURE", False))
    session_days: int = field(default_factory=lambda: int(os.environ.get("SESSION_DAYS", 30)))
    engine_mode: str = field(default_factory=lambda: os.environ.get("ENGINE_MODE", "inprocess"))
    engine_url: str = field(default_factory=lambda: os.environ.get("ENGINE_URL", "http://localhost:8001"))
    web_dist: str = field(default_factory=lambda: os.environ.get("WEB_DIST", str(ROOT / "apps" / "web" / "dist")))
    locales_dir: str = field(default_factory=lambda: str(ROOT / "packages" / "i18n" / "locales"))
    migrations_dir: str = field(default_factory=lambda: str(ROOT / "db" / "migrations"))
    guest_messages_per_day: int = field(default_factory=lambda: int(os.environ.get("GUEST_AI_MESSAGES_PER_DAY", 5)))
    min_age: int = field(default_factory=lambda: int(os.environ.get("MIN_AGE", 16)))
    retention_days_conversations: int = field(default_factory=lambda: int(os.environ.get("RETENTION_DAYS_CONVERSATIONS", 0)))
    google_client_id: str | None = field(default_factory=lambda: os.environ.get("GOOGLE_CLIENT_ID"))
    google_client_secret: str | None = field(default_factory=lambda: os.environ.get("GOOGLE_CLIENT_SECRET"))
    apple_client_id: str | None = field(default_factory=lambda: os.environ.get("APPLE_CLIENT_ID"))
    apple_team_id: str | None = field(default_factory=lambda: os.environ.get("APPLE_TEAM_ID"))
    apple_key_id: str | None = field(default_factory=lambda: os.environ.get("APPLE_KEY_ID"))
    apple_private_key: str | None = field(default_factory=lambda: os.environ.get("APPLE_PRIVATE_KEY"))
    phone_provider: str = field(default_factory=lambda: os.environ.get("PHONE_OTP_PROVIDER", "disabled"))  # disabled | console | twilio
    policy_version: str = "2026-11"

    @property
    def is_production(self) -> bool:
        return self.env == "production"


settings = Settings()
