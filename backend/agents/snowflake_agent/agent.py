"""
Snowflake Agent definition.

A specialized agent for generating and executing read-only SQL queries
against the Snowflake Analytics warehouse to review data produced by dbt models.
"""

from agno.agent import Agent

from agents.snowflake_agent.instructions import SNOWFLAKE_AGENT_INSTRUCTIONS
from agents.snowflake_agent.tools import build_snowflake_tools
from knowledge.snowflake_knowledge import build_snowflake_knowledge

# ---------------------------------------------------------------------------
# Knowledge (Agentic RAG)
# ---------------------------------------------------------------------------
knowledge = build_snowflake_knowledge()

# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
snowflake_agent = Agent(
    name="snowflake-agent",
    role=(
        "Generate and execute read-only SQL queries against the Snowflake Analytics "
        "warehouse to review data produced by dbt models. Inspect table schemas, "
        "query actual data values, validate metrics, and help debug data issues."
    ),
    tools=build_snowflake_tools(),
    knowledge=knowledge,
    search_knowledge=True,
    instructions=SNOWFLAKE_AGENT_INSTRUCTIONS,
    markdown=True,
)
