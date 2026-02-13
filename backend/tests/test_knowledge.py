"""
Scenario-based tests to verify the dbt-assistant agent retrieves and uses
knowledge from the markdown files in backend/knowledge/.

Each test targets a specific knowledge file (or group of files) and checks
that the agent's response is grounded in that knowledge.
"""

import asyncio
import sys
from pathlib import Path

import pytest
import scenario

# Ensure the backend package root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent_os import dbt_assistant  # noqa: E402


# ---------------------------------------------------------------------------
# Agent adapter
# ---------------------------------------------------------------------------

class DbtAssistantAdapter(scenario.AgentAdapter):
    """Wraps dbt_assistant so the Scenario framework can drive conversations."""

    def __init__(self) -> None:
        self.agent = dbt_assistant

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

async def _run_knowledge_scenario(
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
# dbt-concepts.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_incremental_models() -> None:
    """Agent should explain common incremental model issues from knowledge."""
    await _run_knowledge_scenario(
        name="incremental models knowledge",
        description="User asks about common issues with incremental models in dbt.",
        criteria=[
            "Agent should mention that historical rows may be stale",
            "Agent should explain unique_key behavior for UPDATE vs INSERT",
            "Agent should mention timestamp-based incremental filtering",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_materializations() -> None:
    """Agent should explain the four dbt materialization types."""
    await _run_knowledge_scenario(
        name="dbt materializations",
        description="User asks to explain the different dbt materializations.",
        criteria=[
            "Agent should mention the table materialization",
            "Agent should mention the view materialization",
            "Agent should mention the incremental materialization",
            "Agent should mention the ephemeral materialization",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_dbt_test_types() -> None:
    """Agent should list the built-in dbt tests."""
    await _run_knowledge_scenario(
        name="built-in dbt tests",
        description="User asks what are the built-in dbt tests.",
        criteria=[
            "Agent should mention the not_null test",
            "Agent should mention the unique test",
            "Agent should mention the accepted_values test",
            "Agent should mention the relationships test",
        ],
    )


# ===================================================================
# medallion-architecture.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_medallion_layers() -> None:
    """Agent should describe all medallion architecture layers."""
    await _run_knowledge_scenario(
        name="medallion architecture layers",
        description="User asks what the medallion architecture is.",
        criteria=[
            "Agent should mention the bronze layer",
            "Agent should mention the silver layer",
            "Agent should mention the gold layer",
            "Agent should mention the platinum layer or state it is an extension",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_bronze_layer() -> None:
    """Agent should explain the bronze layer purpose."""
    await _run_knowledge_scenario(
        name="bronze layer purpose",
        description="User asks what the bronze layer does in their data architecture.",
        criteria=[
            "Agent should mention raw data ingestion",
            "Agent should mention minimal transformation such as type casting or column renaming",
            "Agent should mention 1:1 relationship with source data",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_silver_layer() -> None:
    """Agent should explain the silver layer purpose."""
    await _run_knowledge_scenario(
        name="silver layer purpose",
        description="User asks what happens in the silver layer.",
        criteria=[
            "Agent should mention joins between sources",
            "Agent should mention business logic and transformations",
            "Agent should mention dimension and fact tables",
        ],
    )


# ===================================================================
# test-type-patterns.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_relationships_test() -> None:
    """Agent should explain the relationships test in detail."""
    await _run_knowledge_scenario(
        name="relationships test explained",
        description="User asks what a relationships test does in dbt.",
        criteria=[
            "Agent should mention foreign key or referential integrity validation",
            "Agent should mention orphaned references as a failure symptom",
            "Agent should mention checking child values against parent table",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_unique_test_failure() -> None:
    """Agent should explain why a unique test would fail."""
    await _run_knowledge_scenario(
        name="unique test failure causes",
        description="User asks why a unique test would fail in dbt.",
        criteria=[
            "Agent should mention duplicate key values",
            "Agent should mention incremental models or stale data as a potential cause",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_not_null_investigation() -> None:
    """Agent should explain how to investigate a not_null failure."""
    await _run_knowledge_scenario(
        name="not_null investigation",
        description="User asks how to investigate a not_null test failure.",
        criteria=[
            "Agent should mention checking the count of NULL values",
            "Agent should mention looking at upstream source data or transformations",
        ],
    )


# ===================================================================
# root-cause-patterns.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_common_root_causes() -> None:
    """Agent should list common root cause patterns for test failures."""
    await _run_knowledge_scenario(
        name="common root causes",
        description="User asks what are common root causes of dbt test failures.",
        criteria=[
            "Agent should mention stale incremental data as a root cause",
            "Agent should mention mapping gaps or missing dimension records",
            "Agent should mention upstream data quality issues",
        ],
    )


# ===================================================================
# reasoning-workflow.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_investigation_workflow() -> None:
    """Agent should describe the investigation workflow for debugging."""
    await _run_knowledge_scenario(
        name="investigation workflow",
        description="User asks how they should investigate a dbt test failure step by step.",
        criteria=[
            "Agent should mention identifying the test type as a first step",
            "Agent should mention examining compiled SQL or test definitions",
            "Agent should mention querying the actual data to understand the failure",
        ],
    )


# ===================================================================
# query-templates.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_query_templates() -> None:
    """Agent should provide SQL query templates for diagnosing failures."""
    await _run_knowledge_scenario(
        name="diagnostic SQL queries",
        description="User asks for SQL queries to diagnose a relationships test failure.",
        criteria=[
            "Agent should provide a SQL query or template",
            "Agent should include a query that finds missing FK values in the child table",
            "Agent should mention joining child and parent tables or using NOT IN / LEFT JOIN",
        ],
    )


# ===================================================================
# output-format.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_output_format() -> None:
    """Agent should follow the investigation report format."""
    await _run_knowledge_scenario(
        name="investigation report format",
        description="User asks what format should be used when reporting a dbt test failure investigation.",
        criteria=[
            "Agent should mention a structured report format with summary fields",
            "Agent should mention including test name, model, test type, and failure count",
            "Agent should mention including a root cause category or diagnosis section",
        ],
    )


# ===================================================================
# project-specific.md
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_project_schema_structure() -> None:
    """Agent should know the project-specific schema naming conventions."""
    await _run_knowledge_scenario(
        name="project schema structure",
        description="User asks about the Snowflake schema naming conventions used in this dbt project.",
        criteria=[
            "Agent should mention the bronze schema pattern like analytics.bronze_<source>",
            "Agent should mention silver_dim and silver_fact schemas",
            "Agent should mention gold or platinum schema patterns",
        ],
    )
