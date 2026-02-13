"""
Snowflake Agent package.

Encapsulates the snowflake-agent: an Agent specialized in generating and
executing read-only SQL queries against the Snowflake Analytics warehouse
to review data produced by dbt models.
"""

from agents.snowflake_agent.agent import snowflake_agent

__all__ = ["snowflake_agent"]
