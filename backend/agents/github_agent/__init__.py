"""
GitHub Agent package.

Encapsulates the github-agent: an Agent specialized in searching and
fetching dbt model source code, schemas, macros, and dependencies from
the project's GitHub repository.
"""

from agents.github_agent.agent import github_agent

__all__ = ["github_agent"]
