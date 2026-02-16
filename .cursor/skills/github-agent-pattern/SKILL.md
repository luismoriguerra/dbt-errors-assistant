---
name: github-agent-pattern
description: Build GitHub-integrated Agno agents that search and fetch repository files. Use when creating a new GitHub agent, adding repository tools to an agent, integrating PyGithub with Agno, or building agents that interact with GitHub APIs.
---

# GitHub Agent Pattern

Build specialized Agno agents that interact with GitHub repositories using PyGithub. This skill documents the canonical 4-file agent package pattern used in `backend/agents/github_agent/`.

## Quick Start

Scaffold a new GitHub agent in three steps:

### 1. Create the agent package

```
backend/agents/<agent_name>/
  __init__.py       # Re-export the agent instance
  agent.py          # Agent() definition
  tools.py          # Tool functions + error handling + factory
  instructions.py   # Behavioral instructions as list[str]
```

### 2. Define the agent

```python
# backend/agents/<agent_name>/agent.py
from agno.agent import Agent
from agents.<agent_name>.instructions import AGENT_INSTRUCTIONS
from agents.<agent_name>.tools import build_tools

agent_instance = Agent(
    name="<agent-name>",         # kebab-case, used for team delegation routing
    role="<one-sentence scope>", # the team supervisor reads this to decide when to delegate
    tools=build_tools(),
    instructions=AGENT_INSTRUCTIONS,
    markdown=True,
)
```

### 3. Register in the team

```python
# backend/agents/dbt_team.py
from agents.<agent_name> import agent_instance

dbt_team = Team(
    name="dbt-team",
    model=MODEL,
    members=[dbt_agent, github_agent, snowflake_agent, agent_instance],
    ...
)
```

Then add delegation routing rules in `backend/instructions/team.py`.

## Package Structure

Every agent follows the same 4-file layout. Here is the reference implementation:

| File | Purpose | Reference |
|------|---------|-----------|
| `__init__.py` | Clean re-export of the agent instance | `backend/agents/github_agent/__init__.py` |
| `agent.py` | `Agent()` constructor with name, role, tools, instructions | `backend/agents/github_agent/agent.py` |
| `tools.py` | Tool functions, error decorator, client singleton, factory | `backend/agents/github_agent/tools.py` |
| `instructions.py` | Behavioral instructions as `list[str]` | `backend/agents/github_agent/instructions.py` |

### `__init__.py` -- Clean Re-export

```python
"""
Agent package docstring.
"""
from agents.<agent_name>.agent import agent_instance

__all__ = ["agent_instance"]
```

This allows importing as `from agents.<agent_name> import agent_instance`.

## Agent Definition

The `Agent()` constructor in `agent.py` uses these parameters:

```python
from agno.agent import Agent

github_agent = Agent(
    name="github-agent",
    role="Search and fetch dbt model source code, schemas, macros, and dependencies from the GitHub repository. Provide file contents, trace upstream refs/sources, and find related project files.",
    tools=build_github_tools(),
    instructions=GITHUB_AGENT_INSTRUCTIONS,
    markdown=True,
)
```

### Key Parameters

| Parameter | Value | Notes |
|-----------|-------|-------|
| `name` | `"github-agent"` | Kebab-case. The team supervisor uses this to identify the member. |
| `role` | One-sentence scope | The supervisor reads this to decide when to delegate. Be specific. |
| `tools` | `build_github_tools()` | Factory function from `tools.py`. Returns a list of plain functions. |
| `instructions` | `GITHUB_AGENT_INSTRUCTIONS` | Imported from `instructions.py`. List of strings. |
| `markdown` | `True` | Format responses as markdown. |

Do NOT set `model` or `db` on member agents -- they inherit these from the Team.

## Tools Pattern

Tools are the core of the agent. They are plain Python functions with typed arguments and detailed docstrings. The LLM uses the docstring to decide when and how to call each tool.

### Error Handling Decorator

Every tool function is wrapped with an error-handling decorator that catches exceptions and returns user-friendly strings instead of raising. This prevents the agent from crashing on API errors.

```python
import functools
import logging
from github import GithubException

logger = logging.getLogger(__name__)

class ModelNotFoundError(Exception):
    """Raised when a dbt model file cannot be found in the repository."""

def github_error_handler(operation: str):
    """Decorator that wraps GitHub tool functions with standard error handling."""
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
```

The decorator takes an `operation` name (e.g. `"file search"`, `"model fetch"`) used in error messages. It handles three layers:

1. **Domain exceptions** (`ModelNotFoundError`) -- converted to their message string
2. **GitHub API exceptions** (`GithubException`) -- 404s get a short message, others log and return the API error
3. **Generic exceptions** -- logged and returned as strings

### Singleton Client via `@lru_cache`

The GitHub client and repository reference are cached to avoid re-creating connections on every tool call:

```python
from functools import lru_cache
from github import Auth, Github
from config import GITHUB_TOKEN, GITHUB_REPO, GITHUB_DEFAULT_BRANCH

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
```

Private functions prefixed with `_` are not exposed as tools.

### Tool Function Signatures

Each tool is a plain function with:
- **Typed arguments** (`query: str`, `file_path: str`, `model_name: str`)
- **Return type** `str` -- tools always return strings for the LLM to consume
- **Detailed docstring** -- the LLM reads this to decide when/how to call the tool
- **`@github_error_handler` decorator** -- wraps the function for safe error handling

```python
@github_error_handler("file search")
def github_search_files(query: str) -> str:
    """Search the dbt GitHub repository for files matching a query string.

    Use this tool to find dbt models, macros, schema files, or any file
    in the repository by name or content. Returns a list of matching file paths.

    Args:
        query: Search term -- a model name, keyword, or file pattern
               (e.g. 'stg_orders', 'macro', 'schema.yml').

    Returns:
        A formatted string listing matching file paths, or an error message.
    """
    client = _get_github_client()
    search_query = f"{query} repo:{GITHUB_REPO}"
    results = client.search_code(query=search_query)

    matches = []
    for item in results[:15]:  # Cap results to keep context manageable
        matches.append(f"- {item.path}  (score: {item.score})")

    if not matches:
        return f"No files found matching '{query}' in {GITHUB_REPO}."

    header = f"Found {len(matches)} file(s) matching '{query}' in {GITHUB_REPO}:\n"
    return header + "\n".join(matches)
```

### Factory Function

A `build_*_tools()` factory returns the list of tool functions. This keeps the agent definition clean and makes it easy to add/remove tools:

```python
def build_github_tools() -> list:
    """Return the list of GitHub tool functions for the github-agent."""
    return [
        github_search_files,
        github_fetch_file,
        github_fetch_model,
        github_get_dependencies,
    ]
```

### Available Tools Reference

| Tool | Purpose | When to Use |
|------|---------|-------------|
| `github_search_files(query)` | Search repo by keyword/pattern | Finding files when you do not know the exact path |
| `github_fetch_file(file_path)` | Fetch file by exact path | When you know the full path (e.g. `dbt_project.yml`) |
| `github_fetch_model(model_name)` | Fetch `.sql` model by name | When you know the dbt model name (e.g. `stg_orders`) |
| `github_get_dependencies(model_name)` | Parse `ref()` and `source()` deps | Tracing upstream dependencies for a model |

## Instructions Pattern

Agent instructions are a `list[str]` that guide the agent's behavior. Follow this structure:

```python
GITHUB_AGENT_INSTRUCTIONS: list[str] = [
    # 1. Identity statement
    "You are a GitHub repository agent specialized in fetching dbt model source code from the project repository.",

    # 2. General capability overview
    "You have tools to search, fetch, and analyze files in the dbt GitHub repository. Use them to provide source code context when debugging errors.",

    # 3. Tool usage guidelines (one per tool)
    "- Use `github_fetch_model` when you know a model name (e.g. 'stg_orders') to retrieve its SQL source and understand the logic.",
    "- Use `github_get_dependencies` to trace a model's upstream refs and sources. This helps identify if an error is caused by an upstream dependency.",
    "- Use `github_search_files` to find related schema YAML files, macros, or tests when you need broader context.",
    "- Use `github_fetch_file` when you know the exact file path.",

    # 4. Output formatting rules
    "When presenting file contents, always include the file path and a link to the file on GitHub.",
    "When tracing dependencies, present them as a clear list of ref() and source() calls.",
]
```

### Instruction Writing Rules

1. First item: Identity -- who the agent is and what domain it covers
2. Second item: Overview of capabilities and when to use them
3. Middle items: One instruction per tool, explaining WHEN to use it (prefix with `- Use`)
4. Last items: Output formatting and presentation rules
5. Keep each string focused on one concept
6. Reference tool function names in backticks so the agent can match them

## Team Integration

### Registering the Agent

1. Import in `backend/agents/dbt_team.py`:

```python
from agents.github_agent import github_agent
```

2. Add to the `members` list:

```python
dbt_team = Team(
    name="dbt-team",
    model=MODEL,
    members=[dbt_agent, github_agent, snowflake_agent],
    db=team_db,
    instructions=TEAM_INSTRUCTIONS,
    ...
)
```

3. Add delegation routing rules in `backend/instructions/team.py`:

```python
"\n  2. github-agent -- delegate when the question is about:"
"\n     model source code, schema YAML files, macros, file contents,"
"\n     model dependencies (ref/source), or repository contents."
```

4. Export the team in `backend/agents/__init__.py`:

```python
def get_teams() -> list[Team]:
    return [dbt_team]
```

The agent inherits `model` and `db` from the Team -- do not set them on the member agent.

For full team integration details, see [references/TEAM-INTEGRATION.md](references/TEAM-INTEGRATION.md).

## Configuration

### Required Environment Variables

| Variable | Example | Description |
|----------|---------|-------------|
| `GITHUB_TOKEN` | `ghp_xxxxxxxxxxxx` | Personal access token with `repo` scope |
| `GITHUB_REPO` | `org-name/repo-name` | Repository in `owner/repo` format |
| `GITHUB_DEFAULT_BRANCH` | `main` | Branch to fetch files from (defaults to `main`) |

These are defined in `backend/config.py` and loaded from `.env`:

```python
GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO: str = os.getenv("GITHUB_REPO", "")
GITHUB_DEFAULT_BRANCH: str = os.getenv("GITHUB_DEFAULT_BRANCH", "main")
```

### Dependencies

Add `PyGithub` to your project dependencies:

```
PyGithub>=2.1.0
```

## Anti-Patterns

| Do NOT | Do Instead |
|--------|------------|
| Raise exceptions from tool functions | Use the error-handling decorator to catch and return strings |
| Create a new GitHub client on every tool call | Use `@lru_cache(maxsize=1)` for singleton clients |
| Skip docstrings on tool functions | Write detailed docstrings -- the LLM uses them to decide tool usage |
| Hardcode repo name or token in tool code | Import from `config.py`, load from environment variables |
| Set `model` or `db` on member agents | Let them inherit from the Team |
| Return raw exception objects | Return formatted error strings the LLM can reason about |
| Expose private helper functions as tools | Prefix helpers with `_` and only include tool functions in the factory |
| Return unlimited results from searches | Cap results (e.g. `[:15]`) to keep context window manageable |

## Additional Resources

- For detailed tool function walkthrough: [references/TOOLS-DEEP-DIVE.md](references/TOOLS-DEEP-DIVE.md)
- For team supervisor pattern and delegation: [references/TEAM-INTEGRATION.md](references/TEAM-INTEGRATION.md)
- Agno Agent docs: https://docs.agno.com/reference/agents/agent
- PyGithub docs: https://pygithub.readthedocs.io/
