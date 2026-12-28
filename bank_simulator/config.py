"""Settings from the environment (.env) and from config.json."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parent.parent

ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///bank.db"
EXCHANGE_RATE_URL = os.getenv("EXCHANGE_RATE_URL") or "https://api.exchangerate-api.com/v4/latest"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
LOG_FILE = os.getenv("LOG_FILE") or "bank.log"


def load_config() -> dict:
    """Load config.json, falling back to config_sample.json if it doesn't exist."""
    for name in ("config.json", "config_sample.json"):
        path = PROJECT_DIR / name
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError("No config.json or config_sample.json found.")
