"""
Agno Agent definitions.

Exports a factory function that returns all agents for the application.
"""

from agno.agent import Agent

from agents.dbt_assistant import dbt_assistant


def get_agents() -> list[Agent]:
    """Return the list of agents to register with AgentOS."""
    return [dbt_assistant]


__all__ = ["dbt_assistant", "get_agents"]
