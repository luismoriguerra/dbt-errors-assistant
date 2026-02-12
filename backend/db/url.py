import os


def get_db_url() -> str:
    """Build the PostgreSQL connection URL from environment variables."""
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    user = os.getenv("DB_USER", "ai")
    password = os.getenv("DB_PASS", "ai")
    database = os.getenv("DB_DATABASE", "ai")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{database}"
