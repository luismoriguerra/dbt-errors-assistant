"""
Agent instructions and prompt configuration.

Shared instruction components are available here; agent-specific instructions
live within each agent's package under agents/<agent_name>/instructions.py.
"""

from instructions.db_schema import DB_SCHEMA_DESCRIPTION
from instructions.team import TEAM_INSTRUCTIONS

__all__ = ["DB_SCHEMA_DESCRIPTION", "TEAM_INSTRUCTIONS"]
