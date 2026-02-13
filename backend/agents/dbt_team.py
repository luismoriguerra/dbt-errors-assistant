"""
dbt-team definition.

A Team (Supervisor pattern) that coordinates the dbt-agent, github-agent,
and snowflake-agent to provide comprehensive dbt error analysis, debugging,
and data review.
"""

from agno.db.postgres import PostgresDb
from agno.team import Team

from agents.dbt_agent import dbt_agent
from agents.github_agent import github_agent
from agents.snowflake_agent import snowflake_agent
from config import AGENT_DB_URL, MODEL
from instructions.team import TEAM_INSTRUCTIONS

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
team_db = PostgresDb(db_url=AGENT_DB_URL)

# ---------------------------------------------------------------------------
# Team (Supervisor)
# ---------------------------------------------------------------------------
dbt_team = Team(
    name="dbt-team",
    model=MODEL,
    members=[dbt_agent, github_agent, snowflake_agent],
    db=team_db,
    instructions=TEAM_INSTRUCTIONS,
    add_history_to_context=True,
    num_history_runs=10,
    markdown=True,
    show_members_responses=True,
)
