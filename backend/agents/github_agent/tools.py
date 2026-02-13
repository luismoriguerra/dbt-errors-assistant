"""
GitHub tools for fetching dbt model files from the linuxfoundation/lf-dbt repository.

Provides tools that let the agent search for and retrieve dbt model SQL files,
schema YAML files, macros, and other project files to enrich error debugging context.
"""

import functools
import logging
import re
from functools import lru_cache

from github import Auth, Github, GithubException

from config import GITHUB_DEFAULT_BRANCH, GITHUB_REPO, GITHUB_TOKEN

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class ModelNotFoundError(Exception):
    """Raised when a dbt model file cannot be found in the repository."""


# ---------------------------------------------------------------------------
# Error-handling decorator
# ---------------------------------------------------------------------------


def github_error_handler(operation: str):
    """Decorator that wraps GitHub tool functions with standard error handling.

    Catches GithubException and general exceptions, logs them, and returns
    a user-friendly error string instead of raising.
    """

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except ModelNotFoundError as exc:
                return str(exc)
            except GithubException as exc:
                if exc.status == 404:
                    return f"Not found during {operation} in {GITHUB_REPO}."
                logger.error("GitHub %s failed: %s", operation, exc)
                return f"Error during {operation}: {exc.data.get('message', str(exc))}"
            except Exception as exc:
                logger.error("GitHub %s failed: %s", operation, exc)
                return f"Error during {operation}: {exc}"

        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# GitHub client (singleton)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _get_github_client() -> Github:
    """Return a cached, authenticated GitHub client."""
    if not GITHUB_TOKEN:
        raise RuntimeError(
            "GITHUB_TOKEN environment variable is not set. "
            "A personal access token with repo scope is required."
        )
    auth = Auth.Token(GITHUB_TOKEN)
    return Github(auth=auth)


@lru_cache(maxsize=1)
def _get_repo():
    """Return a cached reference to the configured GitHub repository."""
    client = _get_github_client()
    return client.get_repo(GITHUB_REPO)


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------


@github_error_handler("file search")
def github_search_files(query: str) -> str:
    """Search the dbt GitHub repository for files matching a query string.

    Use this tool to find dbt models, macros, schema files, or any file
    in the repository by name or content. Returns a list of matching file paths.

    Args:
        query: Search term -- a model name, keyword, or file pattern (e.g. 'stg_orders', 'macro', 'schema.yml').

    Returns:
        A formatted string listing matching file paths, or an error message.
    """
    client = _get_github_client()
    search_query = f"{query} repo:{GITHUB_REPO}"
    results = client.search_code(query=search_query)

    matches = []
    for item in results[:15]:  # Cap at 15 results to keep context manageable
        matches.append(f"- {item.path}  (score: {item.score})")

    if not matches:
        return f"No files found matching '{query}' in {GITHUB_REPO}."

    header = f"Found {len(matches)} file(s) matching '{query}' in {GITHUB_REPO}:\n"
    return header + "\n".join(matches)


@github_error_handler("file fetch")
def github_fetch_file(file_path: str) -> str:
    """Fetch a file from the dbt GitHub repository by its exact path.

    Use this tool when you know the exact file path. Works for any file type:
    SQL models, YAML schemas, dbt_project.yml, macros, tests, etc.

    Args:
        file_path: The path to the file relative to the repo root (e.g. 'models/silver/dim/dim_users.sql' or 'dbt_project.yml').

    Returns:
        The file content as a string, or an error message if the file is not found.
    """
    repo = _get_repo()
    content = repo.get_contents(file_path, ref=GITHUB_DEFAULT_BRANCH)

    # get_contents can return a list for directories
    if isinstance(content, list):
        entries = [f"- {c.path}  ({'dir' if c.type == 'dir' else c.type})" for c in content]
        return f"'{file_path}' is a directory with {len(entries)} entries:\n" + "\n".join(entries)

    decoded = content.decoded_content.decode("utf-8")
    return (
        f"File: {content.path}\n"
        f"URL: {content.html_url}\n"
        f"---\n"
        f"{decoded}"
    )


@github_error_handler("model fetch")
def github_fetch_model(model_name: str) -> str:
    """Fetch a dbt model SQL file from the GitHub repository by model name.

    Searches for a file named '<model_name>.sql' in the repository and returns
    its content. This is a convenience wrapper around search + fetch.

    Args:
        model_name: The dbt model name without the .sql extension (e.g. 'stg_orders', 'dim_users', 'fct_revenue').

    Returns:
        The SQL content of the model file, or an error message if not found.
    """
    client = _get_github_client()
    search_query = f"filename:{model_name}.sql repo:{GITHUB_REPO}"
    results = client.search_code(query=search_query)

    matches = list(results[:5])
    if not matches:
        raise ModelNotFoundError(
            f"No model file found for '{model_name}' in {GITHUB_REPO}. "
            f"Try using github_search_files with a broader query."
        )

    # Prefer exact filename match
    exact = [m for m in matches if m.name == f"{model_name}.sql"]
    best = exact[0] if exact else matches[0]

    # Fetch the full file content
    repo = _get_repo()
    content = repo.get_contents(best.path, ref=GITHUB_DEFAULT_BRANCH)
    decoded = content.decoded_content.decode("utf-8")

    result = (
        f"Model: {model_name}\n"
        f"Path: {content.path}\n"
        f"URL: {content.html_url}\n"
        f"---\n"
        f"{decoded}"
    )

    # If there were other matches, mention them
    if len(matches) > 1:
        others = [m.path for m in matches if m.path != best.path]
        if others:
            result += f"\n\n---\nOther matches: {', '.join(others)}"

    return result


@github_error_handler("dependency analysis")
def github_get_dependencies(model_name: str) -> str:
    """Fetch a dbt model and parse its ref() and source() dependencies.

    Retrieves the model SQL from GitHub and extracts all upstream dependencies
    by parsing ref('...') and source('...', '...') calls in the Jinja/SQL.

    Args:
        model_name: The dbt model name without the .sql extension (e.g. 'stg_orders').

    Returns:
        A formatted string listing the model's upstream refs and sources, or an error message.
    """
    # Fetch model content -- raises ModelNotFoundError if not found,
    # which the decorator converts to a user-friendly string.
    model_content = github_fetch_model(model_name)

    # Extract the SQL portion (after the --- separator)
    parts = model_content.split("---\n", 2)
    sql = parts[-1] if len(parts) > 1 else model_content

    # Parse ref() calls: {{ ref('model_name') }} or ref("model_name")
    refs = re.findall(r"""\bref\s*\(\s*['"]([^'"]+)['"]\s*\)""", sql)

    # Parse source() calls: {{ source('source_name', 'table_name') }}
    sources = re.findall(
        r"""\bsource\s*\(\s*['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]\s*\)""", sql
    )

    # Build result
    lines = [f"Dependencies for model '{model_name}':\n"]

    if refs:
        lines.append("Upstream refs:")
        for ref in sorted(set(refs)):
            lines.append(f"  - ref('{ref}')")
    else:
        lines.append("Upstream refs: none found")

    if sources:
        lines.append("\nSources:")
        for src_name, tbl_name in sorted(set(sources)):
            lines.append(f"  - source('{src_name}', '{tbl_name}')")
    else:
        lines.append("\nSources: none found")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def build_github_tools() -> list:
    """Return the list of GitHub tool functions for the github-agent."""
    return [
        github_search_files,
        github_fetch_file,
        github_fetch_model,
        github_get_dependencies,
    ]
