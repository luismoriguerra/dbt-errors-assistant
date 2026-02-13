"""
DBT Agent package.

Encapsulates the dbt-agent: an Agent specialized in querying the database
to analyze dbt test failures, error breakdowns, and run metadata.
"""

from agents.dbt_agent.agent import dbt_agent

__all__ = ["dbt_agent"]
