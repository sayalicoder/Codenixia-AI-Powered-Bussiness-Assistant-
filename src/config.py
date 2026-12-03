"""Centralized configuration loader for local (.env) and cloud (Streamlit secrets)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


def _get_setting(key: str, default: str = "") -> str:
    """Read a setting from environment variables, falling back to Streamlit secrets."""
    env_val = os.getenv(key)
    if env_val is not None and env_val.strip() != "":
        return env_val.strip().strip('"').strip("'")

    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key]).strip().strip('"').strip("'")
    except Exception:
        # Streamlit secrets are unavailable outside a Streamlit runtime (e.g., pytest).
        pass

    return default


@dataclass(frozen=True)
class Settings:
    """Application configuration loaded dynamically from env or secrets."""

    gemini_api_key: str
    gemini_model: str
    admin_password: str
    sqlite_db_path: Path
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    admin_email: str
    webhook_url: str

    @property
    def is_smtp_configured(self) -> bool:
        """Return True when SMTP credentials are present."""
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)


def load_settings() -> Settings:
    """Load fresh application settings."""
    load_dotenv(BASE_DIR / ".env", override=True)
    raw_db_path = _get_setting("SQLITE_DB_PATH", "data/assistant.db")
    db_path = Path(raw_db_path)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    raw_port = _get_setting("SMTP_PORT", "587")
    try:
        smtp_port = int(raw_port)
    except ValueError:
        smtp_port = 587

    return Settings(
        gemini_api_key=_get_setting("GEMINI_API_KEY", ""),
        gemini_model=_get_setting("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        admin_password=_get_setting("ADMIN_PASSWORD", "admin123"),
        sqlite_db_path=db_path,
        smtp_host=_get_setting("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=smtp_port,
        smtp_user=_get_setting("SMTP_USER", ""),
        smtp_password=_get_setting("SMTP_PASSWORD", ""),
        admin_email=_get_setting("ADMIN_EMAIL", ""),
        webhook_url=_get_setting("WEBHOOK_URL", ""),
    )
