"""
dbt-assistant agent definition.

Composes model, tools, knowledge, instructions, and storage into a single agent.
"""

from agno.agent import Agent
from agno.db.postgres import PostgresDb

from config import AGENT_DB_URL, MODEL
from instructions import AGENT_INSTRUCTIONS
from knowledge import build_knowledge
from tools import get_tools

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
agent_db = PostgresDb(db_url=AGENT_DB_URL)

# ---------------------------------------------------------------------------
# Knowledge (Agentic RAG)
# ---------------------------------------------------------------------------
knowledge = build_knowledge()

# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
dbt_assistant = Agent(
    name="dbt-assistant",
    model=MODEL,
    tools=get_tools(),
    db=agent_db,
    knowledge=knowledge,
    search_knowledge=True,
    add_history_to_context=True,
    num_history_runs=10,
    markdown=True,
    learning=True,
    instructions=AGENT_INSTRUCTIONS,
)
