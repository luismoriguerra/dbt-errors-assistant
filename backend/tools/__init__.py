"""
Custom Agno Tools.

Provides a factory that returns the tool list for the dbt-assistant agent.
"""

from tools.sql import build_sql_tools


def get_tools() -> list:
    """Return the list of tools for the dbt-assistant agent."""
    return [build_sql_tools()]


__all__ = ["get_tools"]
