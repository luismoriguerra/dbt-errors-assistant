"""
Application configuration -- environment loading, model setup, and shared settings.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Load .env files -- backend/.env first, then root .env
# ---------------------------------------------------------------------------
_backend_env = Path(__file__).resolve().parent / ".env"
_root_env = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_backend_env)
load_dotenv(dotenv_path=_root_env)  # Won't override existing vars

from agno.models.aws import Claude  # noqa: E402 (must come after dotenv)

from db.url import get_db_url  # noqa: E402

# ---------------------------------------------------------------------------
# LLM Model
# ---------------------------------------------------------------------------
MODEL = Claude(
    id=os.environ.get(
        "AGENT_MODEL",
        "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    ),
)

# ---------------------------------------------------------------------------
# Database URLs
# ---------------------------------------------------------------------------
DB_URL = get_db_url(driver="psycopg2")
AGENT_DB_URL = get_db_url(driver="psycopg")

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
]

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

# ---------------------------------------------------------------------------
# Upload limits
# ---------------------------------------------------------------------------
MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))  # 50 MB

# ---------------------------------------------------------------------------
# GitHub (private repo access for dbt model context)
# ---------------------------------------------------------------------------
GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO: str = os.getenv("GITHUB_REPO", "linuxfoundation/lf-dbt")
GITHUB_DEFAULT_BRANCH: str = os.getenv("GITHUB_DEFAULT_BRANCH", "main")
