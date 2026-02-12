# DBT Debug Agent — Application Plan

## 1. Project Overview

**Name:** DBT Debug Agent
**Purpose:** An AI-powered agent application that ingests dbt daily build logs, categorizes errors, and provides interactive debugging capabilities by cross-referencing dbt models in GitHub, tracing dependencies, and running validation SQL queries against Snowflake.

**Stack:**
- **Backend Framework:** Agno (Python agent framework)
- **Runtime:** AgentOS (FastAPI-based production runtime)
- **Frontend:** agent-ui (Next.js chat interface) + custom React pages
- **Database:** SQLite (log storage & session persistence)
- **LLM:** Claude Sonnet 4.5 (via `agno.models.anthropic`)
- **Integrations:** GitHub API, Snowflake MCP, dbt manifest/logs

---

## 2. Architecture

```
┌──────────────────────────────────────────────────────────┐
│                      agent-ui (Next.js)                  │
│  ┌────────────┐  ┌────────────────┐  ┌────────────────┐ │
│  │ Upload Page │  │ Error Dashboard│  │  Debug Chat    │ │
│  │  (Form)     │  │ (Categorized)  │  │  (per error)   │ │
│  └──────┬─────┘  └───────┬────────┘  └───────┬────────┘ │
│         │                │                    │          │
└─────────┼────────────────┼────────────────────┼──────────┘
          │                │                    │
          ▼                ▼                    ▼
┌──────────────────────────────────────────────────────────┐
│                  AgentOS (FastAPI :7777)                  │
│                                                          │
│  ┌─────────────────┐  ┌──────────────────────────────┐   │
│  │  Log Processor   │  │     Debug Agent (LLM)        │   │
│  │  (Workflow)       │  │                              │   │
│  │                   │  │  Tools:                      │   │
│  │  • Parse JSON     │  │   • github_fetch_model       │   │
│  │  • Categorize     │  │   • github_get_dependencies  │   │
│  │  • Store in SQLite│  │   • snowflake_query (MCP)    │   │
│  │  • Return summary │  │   • get_error_context        │   │
│  │                   │  │   • get_dbt_manifest          │   │
│  └─────────────────┘  └──────────────────────────────┘   │
│                                                          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │                  SQLite Database                     │ │
│  │  • dbt_errors (parsed & categorized log entries)    │ │
│  │  • agent sessions (Agno built-in)                   │ │
│  │  • agent memory (Agno built-in)                     │ │
│  └─────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────┘
          │                              │
          ▼                              ▼
   ┌─────────────┐              ┌────────────────┐
   │   GitHub     │              │   Snowflake    │
   │   API/MCP    │              │   (via MCP)    │
   │              │              │                │
   │ • Model SQL  │              │ • Run queries  │
   │ • schema.yml │              │ • Check data   │
   │ • deps graph │              │ • Row counts   │
   └─────────────┘              └────────────────┘
```

---

## 3. Data Model — SQLite Schema

```sql
-- Core table for parsed dbt log errors
CREATE TABLE dbt_errors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL,          -- unique ID per uploaded log file
    run_date        TEXT,                   -- date of the dbt run
    uploaded_at     TEXT DEFAULT (datetime('now')),

    -- Error identification
    model_unique_id TEXT,                   -- e.g. "model.project.stg_orders"
    model_name      TEXT,                   -- e.g. "stg_orders"
    model_path      TEXT,                   -- e.g. "models/staging/stg_orders.sql"
    resource_type   TEXT,                   -- model | test | seed | snapshot | source
    node_status     TEXT,                   -- error | fail | warn | skipped

    -- Categorization
    error_category  TEXT,                   -- compilation | runtime | test_failure
                                            -- | dependency | permission | schema
                                            -- | data_quality | connection | unknown
    severity        TEXT DEFAULT 'error',   -- error | warning | info

    -- Error details
    error_message   TEXT,                   -- full error message
    error_summary   TEXT,                   -- short 1-line summary
    compiled_sql    TEXT,                   -- compiled SQL if available
    raw_log_entry   TEXT,                   -- original JSON entry

    -- Dependency context
    depends_on      TEXT,                   -- JSON array of upstream dependencies
    tags            TEXT,                   -- JSON array of dbt tags

    -- Debug tracking
    debug_status    TEXT DEFAULT 'open',    -- open | investigating | resolved
    debug_notes     TEXT,                   -- agent findings / user notes
    resolved_at     TEXT
);

CREATE INDEX idx_errors_run_id ON dbt_errors(run_id);
CREATE INDEX idx_errors_category ON dbt_errors(error_category);
CREATE INDEX idx_errors_model ON dbt_errors(model_name);
CREATE INDEX idx_errors_status ON dbt_errors(debug_status);

-- Summary view for dashboard
CREATE VIEW error_summary AS
SELECT
    run_id,
    run_date,
    error_category,
    severity,
    COUNT(*) as error_count,
    GROUP_CONCAT(DISTINCT model_name) as affected_models
FROM dbt_errors
GROUP BY run_id, run_date, error_category, severity;
```

---

## 4. Error Categorization Logic

When parsing dbt log JSON files, errors are classified into these categories based on pattern matching on the error message and node status:

| Category | Detection Pattern | Examples |
|---|---|---|
| `compilation` | "Compilation Error", "syntax error", "Encountered" | Jinja syntax errors, invalid ref() |
| `runtime` | "Runtime Error", "Database Error" | SQL execution failures |
| `test_failure` | resource_type = "test", status = "fail" | unique, not_null, accepted_values |
| `dependency` | "depends on", "was not found", "Relation" | Missing upstream model/source |
| `permission` | "permission denied", "Access Denied", "insufficient" | Snowflake role/grant issues |
| `schema` | "schema", "column", "invalid type", "does not exist" | Column mismatches, missing tables |
| `data_quality` | "accepted_values", "relationship", custom test fail | Data integrity test failures |
| `connection` | "connection", "timeout", "could not connect" | Snowflake connectivity issues |
| `freshness` | "source freshness", "stale" | Source freshness warnings |
| `unknown` | No match | Fallback category |

---

## 5. Agent Design

### 5.1 Log Processor Workflow

This is an Agno **Workflow** (not a chat agent) that handles file upload and processing:

```python
# workflows/log_processor.py
from agno.workflow import Workflow

class DbtLogProcessor(Workflow):
    name = "dbt_log_processor"
    description = "Parse dbt build logs, categorize errors, store in database"

    # Steps:
    # 1. Receive uploaded JSON file content
    # 2. Parse JSON structure (handles run_results.json and logs.json formats)
    # 3. Extract error/failure/warning entries
    # 4. Classify each entry into error_category
    # 5. Store all entries in SQLite dbt_errors table
    # 6. Return summary: { run_id, total_errors, by_category: {...} }
```

### 5.2 Debug Agent

The primary interactive agent for investigating specific errors:

```python
# agents/debug_agent.py
from agno.agent import Agent
from agno.models.anthropic import Claude
from agno.db.sqlite import SqliteDb
from agno.tools.mcp import MCPTools

debug_agent = Agent(
    name="DBT Debug Agent",
    model=Claude(id="claude-sonnet-4-5"),
    db=SqliteDb(db_file="dbt_debug.db"),
    description="Expert dbt debugger that investigates build errors",
    instructions=[
        "You are an expert dbt analytics engineer and debugger.",
        "When given an error, investigate it systematically:",
        "1. Retrieve full error context from the database",
        "2. Fetch the model SQL file from GitHub",
        "3. Trace upstream dependencies and fetch those too",
        "4. Analyze the error message against the SQL logic",
        "5. Generate diagnostic SQL queries to verify data state",
        "6. Run diagnostic queries via Snowflake to confirm hypotheses",
        "7. Provide a root cause analysis and recommended fix",
        "Always show your reasoning step by step.",
        "When suggesting fixes, show the exact SQL/Jinja changes needed.",
    ],
    tools=[
        # Custom tools (see section 5.3)
        get_error_context,
        list_errors_by_category,
        update_error_status,
        github_fetch_model,
        github_fetch_file,
        github_get_dependencies,
        github_search_models,
        generate_diagnostic_sql,
        # Snowflake via MCP
        MCPTools(
            url="<snowflake-mcp-server-url>",
            transport="streamable-http"
        ),
    ],
    add_history_to_context=True,
    markdown=True,
    show_tool_calls=True,
)
```

### 5.3 Custom Tools

```python
# tools/db_tools.py — SQLite error database access

def get_error_context(error_id: int) -> dict:
    """Retrieve full error details by ID including raw log,
    compiled SQL, dependencies, and any debug notes."""

def list_errors_by_category(run_id: str, category: str = None) -> list:
    """List all errors for a run, optionally filtered by category.
    Returns: error_id, model_name, error_summary, severity, debug_status."""

def update_error_status(error_id: int, status: str, notes: str = None) -> dict:
    """Update debug_status and debug_notes for an error.
    Status options: open, investigating, resolved."""


# tools/github_tools.py — GitHub repository access

def github_fetch_model(model_name: str) -> dict:
    """Fetch a dbt model SQL file from GitHub by model name.
    Searches the repository for matching .sql file.
    Returns: { path, content, url }"""

def github_fetch_file(file_path: str) -> dict:
    """Fetch any file from the dbt GitHub repo by exact path.
    Useful for schema.yml, dbt_project.yml, macros, etc.
    Returns: { path, content, url }"""

def github_get_dependencies(model_name: str) -> dict:
    """Parse a model file to extract ref() and source() calls.
    Recursively traces the dependency tree up to 3 levels.
    Returns: { model, upstream: [...], downstream: [...] }"""

def github_search_models(query: str) -> list:
    """Search the dbt repo for files matching a query string.
    Useful for finding related models, macros, or configs.
    Returns: list of { path, name, type }"""


# tools/sql_tools.py — SQL generation helpers

def generate_diagnostic_sql(model_name: str, error_type: str, context: dict) -> str:
    """Generate Snowflake SQL queries to diagnose a specific error.
    Examples:
      - Row counts for source tables
      - NULL checks on join keys
      - Duplicate detection for uniqueness failures
      - Schema comparison between expected and actual
    Returns: SQL string ready to execute via Snowflake MCP."""
```

---

## 6. AgentOS Configuration

```python
# agent_os.py — Main application entry point

from agno.os import AgentOS
from agno.os.config import AgentOSConfig, ChatConfig

from agents.debug_agent import debug_agent
from workflows.log_processor import DbtLogProcessor

log_processor = DbtLogProcessor()

agent_os = AgentOS(
    name="DBT Debug Agent",
    description="Debug and review dbt build errors with AI assistance",
    agents=[debug_agent],
    workflows=[log_processor],
    config=AgentOSConfig(
        chat=ChatConfig(
            quick_prompts={
                "dbt-debug-agent": [
                    "Show me all errors from the latest run",
                    "What are the most common error categories?",
                    "Investigate the first compilation error",
                    "Check if source tables have fresh data",
                ]
            }
        ),
    ),
)

app = agent_os.get_app()

# --- Custom API endpoints (beyond AgentOS defaults) ---

from fastapi import UploadFile, File
from fastapi.responses import JSONResponse

@app.post("/api/upload-logs")
async def upload_logs(file: UploadFile = File(...)):
    """Custom endpoint for the upload form.
    Parses the dbt log JSON, categorizes errors, stores in SQLite.
    Returns a run summary with error counts by category."""
    content = await file.read()
    result = log_processor.run(json_content=content)
    return JSONResponse(content=result)

@app.get("/api/runs")
async def list_runs():
    """List all uploaded log runs with summary stats."""
    ...

@app.get("/api/runs/{run_id}/errors")
async def get_run_errors(run_id: str, category: str = None):
    """Get all errors for a run, optionally filtered by category."""
    ...

@app.get("/api/errors/{error_id}")
async def get_error_detail(error_id: int):
    """Get full error detail including raw log and compiled SQL."""
    ...

if __name__ == "__main__":
    agent_os.serve(app="agent_os:app", reload=True)
```

---

## 7. Frontend — agent-ui Customization

The app extends the default agent-ui (Next.js) with three custom pages and a shared layout:

### 7.1 Page Structure

```
agent-ui/
├── app/
│   ├── layout.tsx              # Shared layout with sidebar navigation
│   ├── page.tsx                # Home → Upload page
│   ├── dashboard/
│   │   └── page.tsx            # Error dashboard (categorized view)
│   ├── debug/
│   │   └── [errorId]/
│   │       └── page.tsx        # Debug chat for specific error
│   └── api/                    # Proxied to AgentOS :7777
├── components/
│   ├── upload-form.tsx         # JSON file upload with drag & drop
│   ├── error-table.tsx         # Sortable/filterable error table
│   ├── error-card.tsx          # Single error summary card
│   ├── category-chart.tsx      # Error distribution chart (recharts)
│   ├── dependency-graph.tsx    # Model dependency visualization
│   └── debug-chat.tsx          # Extends agent-ui chat with error context
```

### 7.2 Page Descriptions

**Page 1 — Upload (`/`)**
- Drag-and-drop or file picker for dbt log JSON files
- Accepts `run_results.json` or custom consolidated log formats
- Shows upload progress bar
- On completion, displays run summary: total errors, warnings, by category
- "View Errors →" button navigates to dashboard

**Page 2 — Error Dashboard (`/dashboard?run_id=xxx`)**
- Top bar: run selector dropdown, date, overall stats
- Category breakdown: horizontal bar chart (recharts) showing error distribution
- Filter chips: click a category to filter
- Error table: sortable columns (model, category, severity, status)
- Each row is clickable → navigates to debug page
- Status badge: open (red), investigating (yellow), resolved (green)
- Bulk actions: mark multiple as resolved, export to CSV

**Page 3 — Debug Chat (`/debug/[errorId]`)**
- Split layout:
  - **Left panel (40%):** Error context card showing model name, error message, category, compiled SQL, dependencies list, and dependency mini-graph
  - **Right panel (60%):** Chat interface (agent-ui chat component) pre-loaded with error context
- The chat session starts with the agent auto-loading the error context
- Initial agent message: summary of the error and proposed investigation plan
- User can give orders like "fetch the upstream model", "run a row count on source_orders", "show me the fix"
- Tool call results are rendered inline (SQL results as tables, code as syntax-highlighted blocks)
- Action buttons: "Mark Resolved", "Add Notes", "Back to Dashboard"

---

## 8. Project File Structure

```
dbt-debug-agent/
│
├── agent_os.py                     # Main entry point — AgentOS setup
├── pyproject.toml                  # Python dependencies
├── .env.example                    # Environment variables template
├── config.yaml                     # AgentOS YAML config (optional)
│
├── agents/
│   ├── __init__.py
│   └── debug_agent.py             # Debug Agent definition
│
├── workflows/
│   ├── __init__.py
│   └── log_processor.py           # Log upload & parse workflow
│
├── tools/
│   ├── __init__.py
│   ├── db_tools.py                # SQLite error DB read/write tools
│   ├── github_tools.py            # GitHub repo access tools
│   ├── sql_tools.py               # Diagnostic SQL generation
│   └── categorizer.py             # Error classification logic
│
├── db/
│   ├── __init__.py
│   ├── schema.sql                 # SQLite schema definitions
│   └── connection.py              # DB connection helper
│
├── tests/
│   ├── test_categorizer.py        # Unit tests for error classification
│   ├── test_log_parser.py         # Tests for JSON parsing
│   ├── test_github_tools.py       # Tests for GitHub integration
│   └── fixtures/
│       └── sample_run_results.json
│
├── ui/                            # Extended agent-ui (fork or overlay)
│   ├── package.json
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx               # Upload page
│   │   ├── dashboard/page.tsx     # Error dashboard
│   │   └── debug/[errorId]/page.tsx
│   └── components/
│       ├── upload-form.tsx
│       ├── error-table.tsx
│       ├── category-chart.tsx
│       ├── dependency-graph.tsx
│       └── debug-chat.tsx
│
└── docs/
    ├── setup.md                   # Local development setup guide
    └── architecture.md            # This plan
```

---

## 9. Environment & Configuration

```env
# .env.example

# LLM
ANTHROPIC_API_KEY=sk-ant-...

# GitHub (for dbt model repo access)
GITHUB_TOKEN=ghp_...
GITHUB_REPO_OWNER=your-org
GITHUB_REPO_NAME=dbt-project
GITHUB_DEFAULT_BRANCH=main

# Snowflake MCP Server
SNOWFLAKE_MCP_URL=http://localhost:8811
# Or direct Snowflake credentials if using custom tool:
SNOWFLAKE_ACCOUNT=xxx.us-east-1
SNOWFLAKE_USER=dbt_agent
SNOWFLAKE_PASSWORD=...
SNOWFLAKE_WAREHOUSE=COMPUTE_WH
SNOWFLAKE_DATABASE=ANALYTICS
SNOWFLAKE_SCHEMA=PUBLIC

# App
SQLITE_DB_PATH=./dbt_debug.db
AGENTOS_PORT=7777
AGENTUI_PORT=3000
```

---

## 10. Dependencies

```toml
# pyproject.toml (key dependencies)
[project]
name = "dbt-debug-agent"
requires-python = ">=3.11"

dependencies = [
    "agno[anthropic,sqlite,mcp,github]",
    "fastapi",
    "uvicorn",
    "python-multipart",     # file upload support
    "httpx",                # GitHub API calls
    "snowflake-connector-python",  # optional: direct Snowflake access
]

[project.optional-dependencies]
dev = ["pytest", "ruff", "pre-commit"]
```

---

## 11. User Flow — End to End

```
1. USER opens app at localhost:3000
   └─→ Sees upload page with drag & drop zone

2. USER uploads `run_results.json` from dbt build
   └─→ POST /api/upload-logs
   └─→ Workflow parses JSON, categorizes 47 errors
   └─→ Returns summary: { compilation: 5, test_failure: 28, runtime: 8, ... }
   └─→ UI shows summary cards + "View Dashboard" button

3. USER clicks "View Dashboard"
   └─→ GET /api/runs/{run_id}/errors
   └─→ Dashboard shows bar chart + filterable error table
   └─→ USER clicks category filter "test_failure" → table filters to 28 rows

4. USER clicks on error row: "stg_orders — unique test failed"
   └─→ Navigates to /debug/{error_id}
   └─→ Left panel shows error context card
   └─→ Chat agent auto-starts investigation:

   AGENT: "I can see `stg_orders` has a uniqueness test failure. Let me investigate.
           [Calling: get_error_context(42)]
           [Calling: github_fetch_model('stg_orders')]
           [Calling: github_get_dependencies('stg_orders')]

           The model joins `raw_orders` with `raw_payments` on `order_id`.
           The test expects `order_id` to be unique in the output.
           Let me check for duplicates...

           [Calling: snowflake_query('SELECT order_id, COUNT(*) as cnt
                     FROM analytics.staging.stg_orders GROUP BY 1
                     HAVING cnt > 1 LIMIT 10')]

           Found 23 duplicate order_ids. The issue is that `raw_payments`
           has multiple rows per order (one per payment method).

           **Root cause:** The join is producing a fan-out.
           **Fix:** Add a CTE to aggregate payments before joining:
           ```sql
           WITH payments_agg AS (
               SELECT order_id, SUM(amount) as total_amount
               FROM {{ ref('raw_payments') }}
               GROUP BY 1
           )
           ...
           ```"

5. USER types: "Can you also check if this affects the downstream orders_mart model?"
   └─→ Agent traces downstream dependencies and investigates further

6. USER clicks "Mark Resolved" + adds notes
   └─→ PATCH /api/errors/42 { status: "resolved", notes: "..." }
```

---

## 12. Implementation Phases

### Phase 1 — Foundation (Week 1–2)
- [ ] Project scaffolding: pyproject.toml, folder structure, .env
- [ ] SQLite schema creation and connection helpers
- [ ] Log parser: JSON parsing for `run_results.json` format
- [ ] Error categorizer with pattern-matching rules
- [ ] Upload workflow: parse → categorize → store
- [ ] Custom FastAPI endpoints: upload, list runs, list errors
- [ ] Basic test suite for parser and categorizer

### Phase 2 — Agent & Tools (Week 2–3)
- [ ] GitHub tools: fetch model, fetch file, get dependencies
- [ ] DB tools: get_error_context, list/update errors
- [ ] SQL generation tool for common diagnostic patterns
- [ ] Snowflake MCP integration and testing
- [ ] Debug Agent definition with instructions and all tools
- [ ] AgentOS setup: register agent + workflow, configure chat prompts
- [ ] Test agent via AgentOS API / agent-ui default chat

### Phase 3 — Custom UI (Week 3–4)
- [ ] Fork/extend agent-ui with custom pages
- [ ] Upload page with drag-and-drop
- [ ] Error dashboard with chart + filterable table
- [ ] Debug page with split layout (context + chat)
- [ ] Wire up custom API endpoints to UI
- [ ] Auto-start agent investigation on debug page load

### Phase 4 — Polish & Deploy (Week 5)
- [ ] Error handling and edge cases (malformed JSON, empty runs, etc.)
- [ ] Dependency graph visualization (d3 or react-flow)
- [ ] Export capabilities (CSV, clipboard)
- [ ] Docker Compose for local dev (AgentOS + agent-ui + SQLite)
- [ ] Documentation: setup guide, architecture, usage
- [ ] AgentOS control plane connection for monitoring

---

## 13. Key Design Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Storage | SQLite | Lightweight, no infra needed. Agno has built-in SqliteDb support. Sufficient for log volumes (hundreds of errors per run). |
| GitHub access | Custom tools (httpx) | More control over search/traversal logic than generic MCP. Can parse ref()/source() from SQL. |
| Snowflake access | MCP | Agno has first-class MCP support. Snowflake MCP server handles auth/connection pooling. |
| Error categorization | Rule-based (not LLM) | Deterministic, fast, testable. LLM can do deeper analysis during the debug phase. |
| UI approach | Extended agent-ui | Reuse the battle-tested chat component. Only add custom pages for upload and dashboard. |
| Agent model | Claude Sonnet 4.5 | Good balance of speed, cost, and reasoning for debugging tasks. |

---

## 14. Future Enhancements

- **dbt manifest.json parsing:** Richer dependency graph from the manifest instead of regex parsing of SQL files.
- **Auto-fix PR generation:** Agent creates a GitHub PR with the suggested fix.
- **Scheduled monitoring:** Webhook/cron to auto-ingest logs from dbt Cloud or Airflow.
- **Multi-run comparison:** Compare errors across runs to detect regressions vs. recurring issues.
- **Team collaboration:** Multi-user sessions where engineers can share debug findings.
- **Slack/Teams integration:** Push error summaries and resolution alerts to channels via AgentOS interfaces.
- **Custom evaluation suite:** Agno evals to benchmark agent debugging accuracy over time.
