"""
Agno Agent and Team definitions.

Exports a factory function that returns all teams for the application.
"""

from agno.team import Team

from agents.dbt_team import dbt_team


def get_teams() -> list[Team]:
    """Return the list of teams to register with AgentOS."""
    return [dbt_team]


__all__ = ["dbt_team", "get_teams"]
