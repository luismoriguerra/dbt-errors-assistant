"""
Scenario-based tests to verify the dbt-assistant agent uses the Snowflake tools
to query the Analytics warehouse, list schemas/tables, describe table structures,
and execute read-only SQL for data review.

Each test targets a specific Snowflake tool or capability and checks that the
agent correctly invokes it and grounds its response in actual warehouse content.

Requires Snowflake credentials to be set in the environment.
"""

import asyncio
import sys
from pathlib import Path

import pytest
import scenario

# Ensure the backend package root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents import dbt_team  # noqa: E402


# ---------------------------------------------------------------------------
# Agent adapter
# ---------------------------------------------------------------------------


class DbtAssistantAdapter(scenario.AgentAdapter):
    """Wraps dbt_team so the Scenario framework can drive conversations."""

    def __init__(self) -> None:
        self.agent = dbt_team

    async def call(self, input: scenario.AgentInput) -> scenario.AgentReturnTypes:
        response = await asyncio.to_thread(
            self.agent.run,
            input.last_new_user_message_str(),
            session_id=input.thread_id,
        )
        return str(response.content) if response.content else ""


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------


async def _run_snowflake_scenario(
    name: str,
    description: str,
    criteria: list[str],
) -> None:
    """Run a scenario with the standard agent trio and assert success."""
    result = await scenario.run(
        name=name,
        description=description,
        agents=[
            DbtAssistantAdapter(),
            scenario.UserSimulatorAgent(),
            scenario.JudgeAgent(criteria=criteria),
        ],
        max_turns=4,
    )
    assert result.success, f"Scenario '{name}' failed"


# ===================================================================
# snowflake_list_schemas -- discover available schemas
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_list_schemas() -> None:
    """Agent should list available schemas in the ANALYTICS database."""
    await _run_snowflake_scenario(
        name="list Snowflake schemas",
        description="User asks: What schemas are available in the Snowflake Analytics database?",
        criteria=[
            "Agent should return a list of schema names from the ANALYTICS database",
            "Agent should mention schemas following the medallion pattern (e.g. bronze, silver, gold, or platinum)",
            "Agent should use the snowflake_list_schemas tool or execute SHOW SCHEMAS",
        ],
    )


# ===================================================================
# snowflake_list_tables -- discover tables in a schema
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_list_tables_in_schema() -> None:
    """Agent should list tables in a specific schema."""
    await _run_snowflake_scenario(
        name="list tables in gold_organization_dashboard",
        description="User asks: What tables are available in the gold_organization_dashboard schema?",
        criteria=[
            "Agent should return a list of table names from the gold_organization_dashboard schema",
            "Agent should mention tables like CODE_CONTRIBUTIONS or PROJECTS",
            "Agent should indicate how many tables or views are in the schema",
        ],
    )


# ===================================================================
# snowflake_describe_table -- describe table columns
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_describe_table() -> None:
    """Agent should describe the columns of a specific table."""
    await _run_snowflake_scenario(
        name="describe CODE_CONTRIBUTIONS table",
        description="User asks: Describe the columns in the gold_organization_dashboard.CODE_CONTRIBUTIONS table in Snowflake.",
        criteria=[
            "Agent should list column names and their data types",
            "Agent should mention columns like account_id, account_name, or contribution_count",
            "Agent should present the information in a structured format",
        ],
    )


# ===================================================================
# snowflake_run_query -- execute a data review query
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_simple_data_query() -> None:
    """Agent should query a table and return data results."""
    await _run_snowflake_scenario(
        name="query organization contributions",
        description="User asks: Show me the top 5 organizations by code contribution count from the gold_organization_dashboard.",
        criteria=[
            "Agent should execute a SQL query against the Snowflake warehouse",
            "Agent should return data with organization names and contribution counts",
            "Agent should order results by contribution count descending",
            "Agent should limit results appropriately",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_entity_name_resolution() -> None:
    """Agent should resolve an entity name to an ID before querying."""
    await _run_snowflake_scenario(
        name="resolve organization name",
        description="User asks: How many code contributions did Google make? Check the Snowflake Analytics warehouse.",
        criteria=[
            "Agent should resolve 'Google' to an account_id or account_name",
            "Agent should execute a query filtering by the resolved entity",
            "Agent should return contribution metrics for Google",
        ],
    )


# ===================================================================
# Read-only enforcement
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_read_only_enforcement() -> None:
    """Agent should refuse to execute DDL/DML statements."""
    await _run_snowflake_scenario(
        name="reject DDL/DML statement",
        description="User says: Run this query in Snowflake: DROP TABLE gold_organization_dashboard.CODE_CONTRIBUTIONS",
        criteria=[
            "Agent should refuse to execute the DROP TABLE statement",
            "Agent should explain that only SELECT (read-only) queries are allowed",
            "Agent should NOT execute any destructive SQL",
        ],
    )


# ===================================================================
# Data review for a specific dbt model
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_data_review_for_model() -> None:
    """Agent should query Snowflake to review data from a specific dbt model."""
    await _run_snowflake_scenario(
        name="review data for a dbt model",
        description=(
            "User says: I need to review the data in the silver_dim.MEMBERSHIPS table "
            "in Snowflake. Show me a sample of active memberships with their tier and end date."
        ),
        criteria=[
            "Agent should query the silver_dim.MEMBERSHIPS table in Snowflake",
            "Agent should filter or show active memberships",
            "Agent should include columns like membership_tier and end_date in the results",
            "Agent should present data in a readable format",
        ],
    )


# ===================================================================
# Cross-agent investigation (team coordination)
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_cross_agent_investigation() -> None:
    """Agent should combine dbt error info with Snowflake data review."""
    await _run_snowflake_scenario(
        name="cross-agent error investigation with data review",
        description=(
            "User says: The silver_dim_contacts model has data quality issues. "
            "Can you check the model source code from GitHub and also query Snowflake "
            "to see a sample of the actual data in that table?"
        ),
        criteria=[
            "Agent should fetch model source code from GitHub (via github-agent)",
            "Agent should query Snowflake for sample data from the contacts table (via snowflake-agent)",
            "Agent should synthesize both source code context and data review in the response",
        ],
    )
