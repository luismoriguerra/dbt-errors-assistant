"""
Scenario-based tests to verify the dbt-assistant agent uses the GitHub tools
to fetch model source code, trace dependencies, and search files from the
linuxfoundation/lf-dbt private repository.

Each test targets a specific GitHub tool and checks that the agent correctly
invokes it and grounds its response in actual repository content.

Requires GITHUB_TOKEN to be set in the environment with access to the repo.
"""

import asyncio
import sys
from pathlib import Path

import pytest
import scenario

# Ensure the backend package root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents import dbt_assistant  # noqa: E402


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

async def _run_github_scenario(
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
# github_fetch_model -- retrieve model source code
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_fetch_model_by_name() -> None:
    """Agent should fetch a silver dim model from GitHub and show its SQL."""
    await _run_github_scenario(
        name="fetch silver_dim_contacts model",
        description="User asks: Show me the source code for the silver_dim_contacts model from the GitHub repo.",
        criteria=[
            "Agent should display SQL or Jinja code from the silver_dim_contacts model",
            "Agent should mention ref() calls to upstream models such as bronze_snowflake_hubspot_contacts or silver_dim_companies",
            "Agent should indicate the file path within the repository",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_fetch_bronze_model() -> None:
    """Agent should fetch a bronze staging model and show its Jinja/SQL."""
    await _run_github_scenario(
        name="fetch stg_reddit_ads__ad model",
        description="User asks: Can you show me the stg_reddit_ads__ad model from GitHub?",
        criteria=[
            "Agent should display the SQL or Jinja content of the stg_reddit_ads__ad model",
            "Agent should mention fivetran_utils or fill_staging_columns macro usage",
            "Agent should mention the file is located under models/bronze/",
        ],
    )


# ===================================================================
# github_get_dependencies -- trace upstream dependencies
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_trace_model_dependencies() -> None:
    """Agent should trace and report upstream dependencies of a model."""
    await _run_github_scenario(
        name="trace silver_dim_contacts dependencies",
        description="User asks: What are the upstream dependencies of the silver_dim_contacts model?",
        criteria=[
            "Agent should mention bronze_snowflake_hubspot_contacts as an upstream ref",
            "Agent should mention silver_dim_companies as an upstream ref",
            "Agent should present the dependencies as a list of ref() calls",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_investigate_error_with_dependencies() -> None:
    """Agent should combine dependency tracing with model source fetching."""
    await _run_github_scenario(
        name="investigate silver_dim_contacts with dependencies",
        description=(
            "User says: The silver_dim_contacts model has a test failure. "
            "Can you check what models it depends on and fetch the main model code?"
        ),
        criteria=[
            "Agent should fetch the silver_dim_contacts model source code from GitHub",
            "Agent should list upstream dependencies including bronze_snowflake_hubspot_contacts",
            "Agent should show SQL or Jinja content from the model",
        ],
    )


# ===================================================================
# github_search_files -- search for files in the repo
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_search_for_schema_files() -> None:
    """Agent should search the repo and return matching file paths."""
    await _run_github_scenario(
        name="search for silver dim schema files",
        description="User asks: Search the GitHub repo for schema YAML files related to silver dim models.",
        criteria=[
            "Agent should return a list of file paths from the repository",
            "Agent should include paths that contain 'silver' or 'dim' or 'schema'",
            "Agent should mention the files are from the linuxfoundation/lf-dbt repository",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_search_for_macros() -> None:
    """Agent should search and find macro files in the repo."""
    await _run_github_scenario(
        name="search for macros",
        description="User asks: Search the dbt GitHub repo for macros.",
        criteria=[
            "Agent should return file paths from the repository",
            "Agent should include results from the macros/ directory or mention macro files",
        ],
    )


# ===================================================================
# github_fetch_file -- fetch by exact path
# ===================================================================

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_fetch_dbt_project_config() -> None:
    """Agent should fetch dbt_project.yml and display the project config."""
    await _run_github_scenario(
        name="fetch dbt_project.yml",
        description="User asks: Show me the dbt_project.yml configuration from the GitHub repo.",
        criteria=[
            "Agent should display the contents of dbt_project.yml",
            "Agent should mention the project name 'core_warehouse'",
            "Agent should show configuration details such as dbt version or profile",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_fetch_sources_yml() -> None:
    """Agent should fetch sources.yml and display source definitions."""
    await _run_github_scenario(
        name="fetch models/sources.yml",
        description="User asks: Show me the sources.yml file from the models directory in the GitHub repo.",
        criteria=[
            "Agent should display content from the models/sources.yml file",
            "Agent should show source definitions with database or schema references",
        ],
    )
