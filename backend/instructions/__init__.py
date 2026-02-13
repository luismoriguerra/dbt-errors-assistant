"""
Agent instructions and prompt configuration.

Re-exports the final AGENT_INSTRUCTIONS list used by the dbt-assistant agent.
"""

from instructions.dbt_assistant import AGENT_INSTRUCTIONS

__all__ = ["AGENT_INSTRUCTIONS"]
