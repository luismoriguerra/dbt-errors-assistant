# Tools Deep Dive

Detailed walkthrough of the GitHub agent tool implementation in `backend/agents/github_agent/tools.py`.

## Architecture Overview

```
Tool Call from LLM
  |
  v
@github_error_handler("operation")    <-- catches all exceptions, returns strings
  |
  v
tool_function(typed_args) -> str      <-- plain function with docstring
  |
  v
_get_github_client() / _get_repo()    <-- @lru_cache singleton
  |
  v
PyGithub API call                     <-- search_code(), get_contents(), etc.
  |
  v
Formatted string result               <-- always a string the LLM can read
```

## Error Handling Decorator

The `github_error_handler` is a parameterized decorator that wraps every tool function.

### How It Works

```python
def github_error_handler(operation: str):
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

### Exception Hierarchy

| Priority | Exception | Handling | Logged? |
|----------|-----------|----------|---------|
| 1 | `ModelNotFoundError` | Return the exception message directly | No |
| 2 | `GithubException` (404) | Short "Not found" message | No |
| 3 | `GithubException` (other) | Return API error message | Yes |
| 4 | `Exception` (generic) | Return stringified exception | Yes |

### Design Decisions

- **Returns strings, never raises**: The LLM receives the error as text and can reason about it (e.g., suggest a different search query).
- **Parameterized by operation**: The `operation` string (e.g. `"file search"`, `"model fetch"`) makes error messages specific and debuggable.
- **Uses `@functools.wraps`**: Preserves the original function's name and docstring, which the LLM reads to understand the tool.
- **Logs non-trivial errors**: 404s are expected (user asked for a wrong file), but server errors and unexpected exceptions are logged for debugging.

### Adapting for Other APIs

To create an error handler for a different API (e.g., Jira, Slack):

```python
from jira.exceptions import JIRAError

def jira_error_handler(operation: str):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except JIRAError as exc:
                if exc.status_code == 404:
                    return f"Not found during {operation}."
                logger.error("Jira %s failed: %s", operation, exc)
                return f"Error during {operation}: {exc.text}"
            except Exception as exc:
                logger.error("Jira %s failed: %s", operation, exc)
                return f"Error during {operation}: {exc}"
        return wrapper
    return decorator
```

## Client Singleton Pattern

### Implementation

```python
from functools import lru_cache
from github import Auth, Github

@lru_cache(maxsize=1)
def _get_github_client() -> Github:
    if not GITHUB_TOKEN:
        raise RuntimeError(
            "GITHUB_TOKEN environment variable is not set. "
            "A personal access token with repo scope is required."
        )
    auth = Auth.Token(GITHUB_TOKEN)
    return Github(auth=auth)

@lru_cache(maxsize=1)
def _get_repo():
    client = _get_github_client()
    return client.get_repo(GITHUB_REPO)
```

### Why Two Levels of Caching

- `_get_github_client()` -- caches the authenticated `Github` instance. Reused across all tools.
- `_get_repo()` -- caches the `Repository` object. Avoids an API call to resolve `GITHUB_REPO` on every tool invocation.

### Why `lru_cache` Instead of Module-Level Globals

- **Lazy initialization**: The client is only created when a tool is first called, not at import time. This prevents startup failures when `GITHUB_TOKEN` is not set (e.g., during testing).
- **Thread safety**: `lru_cache` is thread-safe in CPython.
- **Testability**: You can clear the cache with `_get_github_client.cache_clear()` in tests.

### Private Prefix Convention

Functions prefixed with `_` are NOT included in the tool list returned by `build_github_tools()`. Only public tool functions are exposed to the LLM.

## Tool Functions

### 1. `github_search_files(query: str) -> str`

**Purpose**: Search the repository for files matching a keyword or pattern.

**When the LLM uses it**: When the user asks about files but does not know the exact path.

**Implementation details**:

```python
@github_error_handler("file search")
def github_search_files(query: str) -> str:
    client = _get_github_client()
    search_query = f"{query} repo:{GITHUB_REPO}"
    results = client.search_code(query=search_query)

    matches = []
    for item in results[:15]:  # Cap at 15 results
        matches.append(f"- {item.path}  (score: {item.score})")

    if not matches:
        return f"No files found matching '{query}' in {GITHUB_REPO}."

    header = f"Found {len(matches)} file(s) matching '{query}' in {GITHUB_REPO}:\n"
    return header + "\n".join(matches)
```

**Key design choices**:
- Caps results at 15 to keep context window manageable
- Uses `client.search_code()` which searches file contents, not just names
- Appends `repo:{GITHUB_REPO}` to scope the search to the configured repository
- Returns a formatted list with scores for the LLM to evaluate relevance

### 2. `github_fetch_file(file_path: str) -> str`

**Purpose**: Fetch a specific file by its exact path relative to the repo root.

**When the LLM uses it**: When the exact path is known (e.g., `dbt_project.yml`, `macros/custom_test.sql`).

**Implementation details**:

```python
@github_error_handler("file fetch")
def github_fetch_file(file_path: str) -> str:
    repo = _get_repo()
    content = repo.get_contents(file_path, ref=GITHUB_DEFAULT_BRANCH)

    # Handle directories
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
```

**Key design choices**:
- Uses `ref=GITHUB_DEFAULT_BRANCH` to always fetch from the configured branch
- Handles directory paths gracefully by listing entries instead of failing
- Includes the GitHub URL in output so the LLM can present a link to the user
- Uses a `---` separator between metadata and file content for clean parsing

### 3. `github_fetch_model(model_name: str) -> str`

**Purpose**: Convenience wrapper that searches for a `.sql` file by model name and fetches its content.

**When the LLM uses it**: When the user mentions a dbt model name (e.g., "show me stg_orders").

**Implementation details**:

```python
@github_error_handler("model fetch")
def github_fetch_model(model_name: str) -> str:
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

    # Mention other matches if any
    if len(matches) > 1:
        others = [m.path for m in matches if m.path != best.path]
        if others:
            result += f"\n\n---\nOther matches: {', '.join(others)}"

    return result
```

**Key design choices**:
- Uses `filename:` search qualifier to match on file name specifically
- Prefers exact filename match over partial matches (avoids `stg_orders_v2.sql` when looking for `stg_orders.sql`)
- Raises `ModelNotFoundError` which the decorator catches -- the error message suggests an alternative tool
- Lists other matches at the bottom for disambiguation
- This is a two-step operation (search then fetch) composed from lower-level PyGithub calls

### 4. `github_get_dependencies(model_name: str) -> str`

**Purpose**: Fetch a model and parse its `ref()` and `source()` dependencies using regex.

**When the LLM uses it**: When tracing upstream dependencies to debug cascading failures.

**Implementation details**:

```python
@github_error_handler("dependency analysis")
def github_get_dependencies(model_name: str) -> str:
    model_content = github_fetch_model(model_name)

    # Extract SQL portion (after the --- separator)
    parts = model_content.split("---\n", 2)
    sql = parts[-1] if len(parts) > 1 else model_content

    # Parse ref() calls
    refs = re.findall(r"""\bref\s*\(\s*['"]([^'"]+)['"]\s*\)""", sql)

    # Parse source() calls
    sources = re.findall(
        r"""\bsource\s*\(\s*['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]\s*\)""", sql
    )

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
```

**Key design choices**:
- Composes on top of `github_fetch_model` -- reuses the search+fetch logic
- Strips the metadata header (above `---`) before parsing to avoid false matches
- Uses regex to parse Jinja `ref('...')` and `source('...', '...')` calls
- Deduplicates and sorts results for clean output
- Handles both single and double quotes in Jinja calls

### Regex Patterns Explained

**ref() pattern**: `\bref\s*\(\s*['"]([^'"]+)['"]\s*\)`

- `\bref` -- word boundary + literal "ref"
- `\s*\(\s*` -- optional whitespace around opening paren
- `['"]([^'"]+)['"]` -- capture group for quoted model name
- `\s*\)` -- closing paren

**source() pattern**: `\bsource\s*\(\s*['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]\s*\)`

- Same structure but with two capture groups separated by a comma

## Factory Function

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

### Why a Factory

- **Centralized tool list**: Adding or removing a tool means changing one place
- **Clean agent definition**: The agent file just calls `build_github_tools()` without importing individual functions
- **Testability**: Tests can call `build_github_tools()` to get the same list the agent uses
- **Conditional tools**: You could add logic to include/exclude tools based on configuration (e.g., skip `github_get_dependencies` if the repo is not a dbt project)

## Adding a New Tool

To add a new tool to the GitHub agent:

1. Write the function in `tools.py` with the `@github_error_handler` decorator:

```python
@github_error_handler("branch list")
def github_list_branches() -> str:
    """List all branches in the repository.

    Use this tool when you need to check which branches exist
    or find a specific feature branch.

    Returns:
        A formatted list of branch names, or an error message.
    """
    repo = _get_repo()
    branches = [b.name for b in repo.get_branches()[:20]]
    return "Branches:\n" + "\n".join(f"- {b}" for b in branches)
```

2. Add it to the factory function:

```python
def build_github_tools() -> list:
    return [
        github_search_files,
        github_fetch_file,
        github_fetch_model,
        github_get_dependencies,
        github_list_branches,  # new tool
    ]
```

3. Add a usage instruction in `instructions.py`:

```python
"- Use `github_list_branches` to see which branches exist in the repository.",
```

4. Update team delegation rules in `backend/instructions/team.py` if the new tool changes the agent's scope.
