"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

ROOT_DIR = Path(__file__).resolve().parents[1]
POLICY_DIR = ROOT_DIR / "data" / "policies"


def database_path() -> Path:
    value = os.getenv("DATABASE_URL", "sqlite:///./data/store.db")
    if not value.startswith("sqlite:///"):
        raise ValueError("This MVP supports SQLite DATABASE_URL values only.")
    raw_path = value.removeprefix("sqlite:///")
    path = Path(raw_path)
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path.resolve()


def session_ttl_hours() -> int:
    try:
        value = int(os.getenv("SESSION_TTL_HOURS", "12"))
    except ValueError as exc:
        raise ValueError("SESSION_TTL_HOURS must be an integer.") from exc
    if value < 1:
        raise ValueError("SESSION_TTL_HOURS must be at least one hour.")
    return value
