import os
from urllib.parse import quote_plus


def get_db_url(driver: str = "psycopg2") -> str:
    """Build the PostgreSQL connection URL from environment variables.

    Args:
        driver: SQLAlchemy driver name. Use "psycopg2" for SQLAlchemy core
                or "psycopg" for agno/async usage.
    """
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "ai")
    password = quote_plus(os.getenv("DB_PASS", "ai"))
    database = os.getenv("DB_DATABASE", "ai")
    return f"postgresql+{driver}://{user}:{password}@{host}:{port}/{database}"
