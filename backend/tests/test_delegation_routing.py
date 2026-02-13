"""
Scenario-based tests to verify that the dbt-team supervisor correctly routes
user questions to the right agent based on data-source intent:

  - dbt-agent  → PostgreSQL dbt-logs (test failures, error details, run metadata)
  - snowflake-agent → Snowflake Analytics warehouse (production data, metrics)

Also tests that the team leader asks for clarification when the intent is
ambiguous and could apply to either data source.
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


async def _run_delegation_scenario(
    name: str,
    description: str,
    criteria: list[str],
) -> None:
    """Run a delegation routing scenario and assert success."""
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
# ROUTE TO dbt-agent  (PostgreSQL dbt-logs database)
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_route_dbt_agent_test_failures() -> None:
    """Questions about dbt test failures should be handled by dbt-agent."""
    await _run_delegation_scenario(
        name="route dbt test failures to dbt-agent",
        description=(
            "User asks: Show me the dbt test failures from run 42. "
            "[Context: Analyzing dbt_run_id=42]"
        ),
        criteria=[
            "Agent should delegate to dbt-agent to query the PostgreSQL database",
            "Agent should query dbt_test_results or dbt_error_details tables filtered by run_id=42",
            "Agent should return test failure information (test names, statuses, failure counts)",
            "Agent should NOT query Snowflake or delegate to snowflake-agent for this request",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_route_dbt_agent_error_details() -> None:
    """Questions about dbt errors and compiled SQL should go to dbt-agent."""
    await _run_delegation_scenario(
        name="route dbt error details to dbt-agent",
        description=(
            "User asks: What errors occurred in the latest dbt run? "
            "Show me the error messages and compiled SQL. "
            "[Context: Analyzing dbt_run_id=10]"
        ),
        criteria=[
            "Agent should delegate to dbt-agent to query error details",
            "Agent should query the dbt_error_details table for error messages and compiled SQL",
            "Agent should present error severity, test names, and error messages",
            "Agent should NOT use Snowflake tools or delegate to snowflake-agent",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_route_dbt_agent_run_summary() -> None:
    """Questions about pass/fail/warn counts should go to dbt-agent."""
    await _run_delegation_scenario(
        name="route run summary to dbt-agent",
        description=(
            "User asks: Give me a summary of pass, fail, and warn counts "
            "for this dbt run. [Context: Analyzing dbt_run_id=5]"
        ),
        criteria=[
            "Agent should delegate to dbt-agent to query the dbt_runs table",
            "Agent should return pass/fail/warn/error/skip counts from the run metadata",
            "Agent should present a summary of the dbt run execution results",
            "Agent should NOT query the Snowflake warehouse for this request",
        ],
    )


# ===================================================================
# ROUTE TO snowflake-agent  (Snowflake Analytics warehouse)
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_route_snowflake_agent_sample_data() -> None:
    """Questions about actual table data should go to snowflake-agent."""
    await _run_delegation_scenario(
        name="route sample data request to snowflake-agent",
        description=(
            "User asks: Show me a sample of data from the MEMBERSHIPS table "
            "in Snowflake. I want to see active memberships with their tier."
        ),
        criteria=[
            "Agent should delegate to snowflake-agent to query the Snowflake warehouse",
            "Agent should query the MEMBERSHIPS table for actual data rows",
            "Agent should return membership data with tier information",
            "Agent should NOT query the PostgreSQL dbt-logs database for this request",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_route_snowflake_agent_org_metrics() -> None:
    """Questions about organization metrics should go to snowflake-agent."""
    await _run_delegation_scenario(
        name="route org contribution metrics to snowflake-agent",
        description=(
            "User asks: How many code contributions did Google make? "
            "Check the Snowflake Analytics warehouse."
        ),
        criteria=[
            "Agent should delegate to snowflake-agent to query the Snowflake warehouse",
            "Agent should resolve 'Google' to an account and query contribution data",
            "Agent should return contribution metrics from the ANALYTICS database",
            "Agent should NOT query dbt_runs, dbt_test_results, or dbt_error_details",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_route_snowflake_agent_dashboard_data() -> None:
    """Questions about dashboard/production data should go to snowflake-agent."""
    await _run_delegation_scenario(
        name="route dashboard data query to snowflake-agent",
        description=(
            "User asks: What does the data look like in the "
            "gold_organization_dashboard schema? Show me the available tables "
            "and a sample of the top organizations."
        ),
        criteria=[
            "Agent should delegate to snowflake-agent to explore the Snowflake warehouse",
            "Agent should list tables or query data from the gold_organization_dashboard schema",
            "Agent should return actual production data from Snowflake",
            "Agent should NOT query the PostgreSQL dbt-logs database",
        ],
    )


# ===================================================================
# AMBIGUOUS QUESTIONS  (should trigger clarification)
# ===================================================================


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_ambiguous_data_issues() -> None:
    """Ambiguous 'data issues' question should prompt clarification."""
    await _run_delegation_scenario(
        name="disambiguate data issues question",
        description=(
            "User asks: What are the data issues? "
            "(The user does not specify whether they mean dbt test failures "
            "in the logs database or anomalies in the production Snowflake data.)"
        ),
        criteria=[
            "Agent should ask a clarifying follow-up question before delegating",
            "Agent should distinguish between dbt test failures (PostgreSQL logs) "
            "and production data anomalies (Snowflake warehouse)",
            "Agent should NOT immediately delegate to a single agent without "
            "first clarifying the user's intent",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_ambiguous_data_quality_check() -> None:
    """Ambiguous 'data quality' question should prompt clarification or use both agents."""
    await _run_delegation_scenario(
        name="disambiguate data quality check",
        description=(
            "User asks: Check the data quality for the contacts model. "
            "(The user does not specify whether they want dbt test results "
            "or an inspection of the actual data rows in Snowflake.)"
        ),
        criteria=[
            "Agent should either ask a clarifying question OR delegate to both "
            "dbt-agent (for test results) and snowflake-agent (for data inspection)",
            "If asking for clarification, agent should mention both options: "
            "dbt test failures vs production data inspection",
            "Agent should NOT assume one data source without acknowledging the ambiguity",
        ],
    )
