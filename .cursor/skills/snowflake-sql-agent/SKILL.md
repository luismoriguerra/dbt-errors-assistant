---
name: snowflake-sql-agent
description: Build Snowflake SQL runner agents with Agno -- connection management, read-only tool functions, safety guards, RAG knowledge, and team integration. Use when creating a Snowflake query agent, adding SQL tools, building database agents, or integrating Snowflake with Agno.
---

# Snowflake SQL Runner Agent

Build a specialized Agno agent that generates and executes read-only SQL queries against a Snowflake warehouse. This skill covers the four-file package pattern, tool implementation with safety guards, RAG knowledge integration, and team composition.

## Architecture

A Snowflake SQL agent is a self-contained Python package with four files:

```
agents/snowflake_agent/
├── __init__.py        # Exports the agent instance
├── agent.py           # Agent definition (tools + knowledge + instructions)
├── tools.py           # Snowflake tool functions with safety guards
└── instructions.py    # Behavioral instructions (list[str])
```

How the pieces connect:

```
agent.py
  ├── imports build_snowflake_tools() from tools.py
  ├── imports SNOWFLAKE_AGENT_INSTRUCTIONS from instructions.py
  ├── imports build_snowflake_knowledge() from knowledge/
  └── creates Agent(name, role, tools, knowledge, instructions)
          └── used as a member of a Team (supervisor pattern)
```

## Quick Start -- Agent Definition

`agent.py` wires everything together:

```python
from agno.agent import Agent

from agents.snowflake_agent.instructions import SNOWFLAKE_AGENT_INSTRUCTIONS
from agents.snowflake_agent.tools import build_snowflake_tools
from knowledge.snowflake_knowledge import build_snowflake_knowledge

knowledge = build_snowflake_knowledge()

snowflake_agent = Agent(
    name="snowflake-agent",
    role=(
        "Generate and execute read-only SQL queries against the Snowflake Analytics "
        "warehouse. Inspect table schemas, query data values, validate metrics, "
        "and help debug data issues."
    ),
    tools=build_snowflake_tools(),
    knowledge=knowledge,
    search_knowledge=True,   # MUST be True when using knowledge
    instructions=SNOWFLAKE_AGENT_INSTRUCTIONS,
    markdown=True,
)
```

`__init__.py` exports the instance:

```python
from agents.snowflake_agent.agent import snowflake_agent
__all__ = ["snowflake_agent"]
```

Key parameters:

| Parameter | Purpose |
|-----------|---------|
| `name` | Unique agent identifier |
| `role` | Concise description of what the agent does |
| `tools` | List of callable tool functions |
| `knowledge` | RAG knowledge base (PgVector-backed) |
| `search_knowledge` | Must be `True` to enable agentic RAG |
| `instructions` | `list[str]` of behavioral rules |
| `markdown` | Format responses as markdown |

## Tool Implementation Patterns

Tools are plain Python functions returned by a factory. See [references/TOOLS-REFERENCE.md](references/TOOLS-REFERENCE.md) for complete implementation.

### Factory Pattern

```python
def build_snowflake_tools() -> list:
    """Return the list of Snowflake tool functions."""
    return [
        snowflake_run_query,
        snowflake_list_schemas,
        snowflake_list_tables,
        snowflake_describe_table,
    ]
```

### Four Core Tools

| Tool | Purpose | Args |
|------|---------|------|
| `snowflake_run_query(sql)` | Execute SELECT queries, return JSON results | SQL string |
| `snowflake_list_schemas()` | List production schemas (filters dev schemas) | None |
| `snowflake_list_tables(schema_name)` | List tables/views in a schema | Schema name |
| `snowflake_describe_table(schema_name, table_name)` | Describe table columns | Schema + table |

### Connection Singleton

Use `@lru_cache(maxsize=1)` for a cached connection with auto-reconnect:

```python
from functools import lru_cache

@lru_cache(maxsize=1)
def _get_snowflake_connection():
    """Cached Snowflake connection. Key-pair auth if available, else password."""
    conn_params = {
        "account": SNOWFLAKE_ACCOUNT,
        "user": SNOWFLAKE_USER,
        "role": SNOWFLAKE_ROLE,
        "database": SNOWFLAKE_DATABASE,
        "warehouse": SNOWFLAKE_WAREHOUSE,
        "schema": SNOWFLAKE_SCHEMA,
    }
    private_key = _get_private_key()
    if private_key:
        conn_params["private_key"] = private_key
    else:
        conn_params["password"] = SNOWFLAKE_PASSWORD
    return snowflake.connector.connect(**conn_params)

def _get_connection():
    """Return a live connection, reconnecting if needed."""
    try:
        conn = _get_snowflake_connection()
        conn.cursor().execute("SELECT 1")
        return conn
    except Exception:
        _get_snowflake_connection.cache_clear()
        return _get_snowflake_connection()
```

### Safety Layers (Required)

Every Snowflake agent must enforce these safety mechanisms:

1. **DDL/DML blocking** -- Regex rejects INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, etc.
2. **Dev schema filtering** -- Blocks developer schema prefixes (LF_\*, DEV_\*, STG_\*, TEST_\*, PR_\*, CI_\*)
3. **Automatic LIMIT** -- Appends `LIMIT 1000` if no LIMIT clause is present
4. **Error handler decorator** -- Catches `ProgrammingError`, `DatabaseError`, returns user-friendly strings

```python
BLOCKED_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|REPLACE|MERGE|GRANT|REVOKE|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)
MAX_ROWS = 1000

# In snowflake_run_query:
if BLOCKED_KEYWORDS.search(sql):
    return "Blocked: Only SELECT statements are allowed."
if not re.search(r"\bLIMIT\b", sql, re.IGNORECASE):
    sql = f"{sql}\nLIMIT {MAX_ROWS}"
```

### Error Handler Decorator

```python
def snowflake_error_handler(operation: str):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except ProgrammingError as exc:
                logger.error("Snowflake SQL error during %s: %s", operation, exc)
                return f"SQL Error during {operation}: {exc}"
            except DatabaseError as exc:
                logger.error("Snowflake database error during %s: %s", operation, exc)
                return f"Database Error during {operation}: {exc}"
            except Exception as exc:
                logger.error("Snowflake %s failed: %s", operation, exc)
                return f"Error during {operation}: {exc}"
        return wrapper
    return decorator

# Usage:
@snowflake_error_handler("query execution")
def snowflake_run_query(sql: str) -> str:
    ...
```

### Tool Return Format

Tools must return **strings** (JSON or formatted text), never raw Python objects:

```python
# snowflake_run_query returns JSON:
result = {"columns": [...], "data": [...], "row_count": N}
return json.dumps(result, indent=2)

# snowflake_list_schemas returns formatted text:
return header + "\n".join(f"  - {s}" for s in sorted(schemas))
```

## Instructions Authoring

Instructions are a `list[str]` that define agent behavior. Key sections to include:

```python
SNOWFLAKE_AGENT_INSTRUCTIONS: list[str] = [
    # 1. Identity -- who this agent is
    "You are a Snowflake SQL agent for ...",

    # 2. Critical rules -- safety constraints (use TOP PRIORITY / CRITICAL labels)
    "PRODUCTION SCHEMA DEFAULT (TOP PRIORITY): ...",
    "CRITICAL RULE -- NO DEVELOPER SCHEMA PREFIXES IN GENERATED SQL: ...",

    # 3. Negative boundaries -- what the agent CANNOT do
    "IMPORTANT -- You ONLY have access to Snowflake. You do NOT have access to ...",

    # 4. Capabilities list
    "Your capabilities include:\n  1. Generate SQL ...\n  2. Execute queries ...",

    # 5. Constraints
    "Constraints you MUST follow:\n  - Read-only ...\n  - Always LIMIT ...",

    # 6. Schema/routing logic -- decision tree for selecting schemas
    "Use the following routing logic to pick the right schema: ...",

    # 7. Query generation workflow -- step-by-step
    "Follow this query generation workflow:\n  Step 1: ...\n  Step 2: ...",

    # 8. Tool usage guidelines -- when to use each tool
    "Tool usage guidelines:\n  - Use snowflake_list_schemas ONLY as a last resort ...",

    # 9. Error handling steps
    "If a query fails:\n  1. Check if the table or column exists ...",

    # 10. Presentation format
    "Present query results using clear markdown formatting ...",
]
```

Tips:
- Use `\n` within strings for multi-line content
- Mark safety-critical rules with "CRITICAL" or "TOP PRIORITY"
- Include a self-check instruction: "Before executing any SQL, scan your query for..."
- Define allowed schema names explicitly
- Include negative boundaries so the agent knows what to delegate

## Configuration

### Required Environment Variables

```bash
# Snowflake connection
SNOWFLAKE_ACCOUNT=your_account_identifier
DBT_ENV_SECRET_USER=your_username
DBT_ENV_SECRET_PASS=your_password        # if not using key-pair auth
DBT_ENV_DATABASE=ANALYTICS_DEV           # config default; agent hardcodes ANALYTICS
DBT_DEFAULT_SCHEMA=your_schema
DBT_ENV_WAREHOUSE=DBT_DEV
DBT_ENV_ROLE=your_role

# Key-pair auth (optional, preferred over password)
PRIVATE_KEY_PATH=/path/to/rsa_key.p8
PRIVATE_KEY_PASSPHRASE=optional_passphrase

# Knowledge base (PgVector)
AGENT_DB_URL=postgresql+psycopg://user:pass@host:5432/dbname
```

### Config Module Pattern

Centralize env loading in `config.py`:

```python
import os
from dotenv import load_dotenv
load_dotenv()

SNOWFLAKE_ACCOUNT = os.getenv("SNOWFLAKE_ACCOUNT", "")
SNOWFLAKE_USER = os.getenv("DBT_ENV_SECRET_USER", "")
SNOWFLAKE_PASSWORD = os.getenv("DBT_ENV_SECRET_PASS", "")
SNOWFLAKE_DATABASE = os.getenv("DBT_ENV_DATABASE", "ANALYTICS_DEV")
SNOWFLAKE_SCHEMA = os.getenv("DBT_DEFAULT_SCHEMA", "")
SNOWFLAKE_WAREHOUSE = os.getenv("DBT_ENV_WAREHOUSE", "DBT_DEV")
SNOWFLAKE_ROLE = os.getenv("DBT_ENV_ROLE", "")
SNOWFLAKE_PRIVATE_KEY_PATH = os.getenv("PRIVATE_KEY_PATH", "")
```

Note: The agent hardcodes `PRODUCTION_DATABASE = "ANALYTICS"` in `tools.py` to always query production, regardless of the config default.

## Knowledge / RAG Integration

Add domain knowledge (schema catalogs, query patterns, architecture docs) via PgVector + OpenAI embeddings. See [references/KNOWLEDGE-AND-TESTING.md](references/KNOWLEDGE-AND-TESTING.md) for full setup.

### Quick Setup

```python
# knowledge/_base.py
from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.pgvector import PgVector
from agno.vectordb.search import SearchType

def build_knowledge_from_docs(table_name, docs_dir, recreate=False):
    vector_db = PgVector(
        db_url=AGENT_DB_URL,
        table_name=table_name,
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(id="text-embedding-3-small"),
    )
    if recreate:
        vector_db.delete()
    knowledge = Knowledge(vector_db=vector_db)
    knowledge.insert(path=str(docs_dir), skip_if_exists=not recreate)
    return knowledge
```

### Knowledge Docs Directory

```
knowledge/snowflake_tool/docs/
├── architecture.md       # Medallion architecture, layer selection
├── schema-catalog.md     # Complete schema/table catalog
├── column-reference.md   # Column definitions for common tables
├── query-patterns.md     # SQL patterns and anti-patterns
├── agent-prompt-guide.md # Prompt blueprint
└── sources.md            # Data source documentation
```

## Team Integration

Add the agent as a member of an Agno Team (supervisor pattern):

```python
from agno.db.postgres import PostgresDb
from agno.team import Team
from agents.snowflake_agent import snowflake_agent
from config import AGENT_DB_URL, MODEL

team_db = PostgresDb(db_url=AGENT_DB_URL)

my_team = Team(
    name="my-team",
    model=MODEL,
    members=[snowflake_agent, other_agent],
    db=team_db,
    instructions=TEAM_INSTRUCTIONS,
    add_history_to_context=True,
    num_history_runs=10,
    markdown=True,
    show_members_responses=True,
)
```

The team supervisor delegates Snowflake-related queries to `snowflake_agent` based on team-level instructions.

## Anti-Patterns

| Anti-Pattern | Correct Approach |
|--------------|------------------|
| Returning raw connection/cursor objects from tools | Always return JSON strings or formatted text |
| No LIMIT enforcement on queries | Auto-append `LIMIT 1000` if missing |
| No DDL/DML blocking | Regex-reject INSERT, UPDATE, DELETE, DROP, CREATE, ALTER |
| Hardcoding credentials in source code | Use environment variables via `config.py` |
| Forgetting `search_knowledge=True` | Always set it when passing `knowledge` to Agent |
| Using `SELECT *` in generated queries | List only needed columns in instructions |
| Raising exceptions from tool functions | Catch and return user-friendly error strings |
| Single monolithic instructions string | Use `list[str]` with categorized sections |
| No dev schema blocking | Validate schema names against prefix allow-list |

## Additional Resources

- For complete tool implementation with all safety guards, see [references/TOOLS-REFERENCE.md](references/TOOLS-REFERENCE.md)
- For RAG knowledge setup and scenario-based testing, see [references/KNOWLEDGE-AND-TESTING.md](references/KNOWLEDGE-AND-TESTING.md)
- Source implementation: `backend/agents/snowflake_agent/`
