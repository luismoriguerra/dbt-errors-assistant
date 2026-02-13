"""
SQL tools configuration for the dbt-assistant agent.

Wraps Agno's built-in SQLTools with the application database URL.
"""

from agno.tools.sql import SQLTools

from config import AGENT_DB_URL


def build_sql_tools() -> SQLTools:
    """Create an SQLTools instance configured for the application database."""
    return SQLTools(db_url=AGENT_DB_URL)
