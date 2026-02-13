"""
GitHub Agent definition.

A specialized agent for searching and fetching dbt model source code,
schemas, macros, and dependencies from the project's GitHub repository.
"""

from agno.agent import Agent

from agents.github_agent.instructions import GITHUB_AGENT_INSTRUCTIONS
from agents.github_agent.tools import build_github_tools

# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------
github_agent = Agent(
    name="github-agent",
    role="Search and fetch dbt model source code, schemas, macros, and dependencies from the GitHub repository. Provide file contents, trace upstream refs/sources, and find related project files.",
    tools=build_github_tools(),
    instructions=GITHUB_AGENT_INSTRUCTIONS,
    markdown=True,
)
