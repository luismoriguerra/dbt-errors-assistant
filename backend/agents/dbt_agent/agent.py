"""
DBT Agent definition.

A specialized agent for querying the database to analyze dbt test failures,
error breakdowns, and run metadata. Uses SQLTools and Agentic RAG knowledge.
"""

from agno.agent import Agent

from agents.dbt_agent.instructions import DBT_AGENT_INSTRUCTIONS
from agents.dbt_agent.tools import build_sql_tools
from knowledge import build_knowledge

# ---------------------------------------------------------------------------
# Knowledge (Agentic RAG)
# ---------------------------------------------------------------------------
knowledge = build_knowledge()

# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
dbt_agent = Agent(
    name="dbt-agent",
    role="Query the database to analyze dbt test failures, error breakdowns, and run metadata. Use SQL to investigate dbt_runs, dbt_test_results, and dbt_error_details tables.",
    tools=[build_sql_tools()],
    knowledge=knowledge,
    search_knowledge=True,
    instructions=DBT_AGENT_INSTRUCTIONS,
    markdown=True,
)
