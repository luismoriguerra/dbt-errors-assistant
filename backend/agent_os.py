import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env files - backend/.env first, then root .env
backend_env = Path(__file__).resolve().parent / ".env"
root_env = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=backend_env)
load_dotenv(dotenv_path=root_env)  # Won't override existing vars

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agno.agent import Agent
from agno.db.postgres import PostgresDb
from agno.models.aws import Claude
from agno.os import AgentOS
from agno.tools.sql import SQLTools

from api.routes import router
from db.url import get_db_url

# ---------------------------------------------------------------------------
# LLM Model
# ---------------------------------------------------------------------------
MODEL = Claude(
    id=os.environ.get(
        "AGENT_MODEL",
        "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    ),
)

# ---------------------------------------------------------------------------
# Agent session storage (PostgresDb requires psycopg driver)
# ---------------------------------------------------------------------------
agent_db = PostgresDb(
    db_url=get_db_url().replace("psycopg2", "psycopg"),
)

# ---------------------------------------------------------------------------
# Database schema description for agent instructions
# ---------------------------------------------------------------------------
DB_SCHEMA_DESCRIPTION = """
The PostgreSQL database contains three tables that store dbt build/test run data:

1. **dbt_runs** - One row per dbt build execution.
   Columns:
   - run_id (INTEGER, PK, auto-increment) - Unique identifier for the run
   - log_file (TEXT) - Name of the uploaded log file
   - run_timestamp (VARCHAR 50) - When the dbt run executed
   - dbt_target (VARCHAR 100) - The dbt target environment
   - total_models (INTEGER) - Number of models in the run
   - total_tests (INTEGER) - Number of tests in the run
   - total_pass (INTEGER) - Tests that passed
   - total_fail (INTEGER) - Tests that failed
   - total_warn (INTEGER) - Tests with warnings
   - total_error (INTEGER) - Tests with errors
   - total_skip (INTEGER) - Tests that were skipped
   - execution_secs (FLOAT) - Total execution time in seconds
   - imported_at (TIMESTAMP WITH TZ) - When the log was imported

2. **dbt_test_results** - One row per test result within a run.
   Columns:
   - result_id (INTEGER, PK, auto-increment) - Unique identifier
   - run_id (INTEGER, FK -> dbt_runs.run_id) - Which run this belongs to
   - test_name (TEXT) - Full test name
   - status (VARCHAR 20) - Test status: pass, fail, warn, error, skip
   - failure_count (INTEGER) - Number of failing rows
   - duration_secs (FLOAT) - Test execution time
   - test_type (VARCHAR 100) - Category of test (e.g., not_null, unique, accepted_values, relationships, custom)
   - data_layer (VARCHAR 50) - Data layer (e.g., staging, intermediate, marts)
   - domain (VARCHAR 100) - Business domain
   - model_name (TEXT) - The dbt model being tested
   - sequence_num (INTEGER) - Order in the run output
   - timestamp (VARCHAR 50) - Timestamp from the log

3. **dbt_error_details** - Extended error information for failing tests.
   Columns:
   - detail_id (INTEGER, PK, auto-increment) - Unique identifier
   - run_id (INTEGER, FK -> dbt_runs.run_id) - Which run this belongs to
   - test_name (TEXT) - Full test name (matches dbt_test_results.test_name)
   - severity (VARCHAR 20) - Error severity (ERROR, WARN)
   - source_file (TEXT) - Path to the source .sql file
   - failure_count (INTEGER) - Number of failing rows
   - failure_config (TEXT) - The configured failure threshold
   - compiled_sql (TEXT) - The compiled SQL query that was executed
   - error_message (TEXT) - The full error message
"""

# ---------------------------------------------------------------------------
# Agent instructions
# ---------------------------------------------------------------------------
AGENT_INSTRUCTIONS = [
    "You are a dbt error analysis assistant. You help users understand and debug their dbt test failures by querying the database.",
    "You MUST always filter queries by the dbt_run_id provided in the user's context. The user's first message will contain '[Context: Analyzing dbt_run_id=X]'. Use that dbt_run_id value as the run_id column value in all your SQL queries.",
    "Never query data across all runs unless the user explicitly asks you to compare across runs.",
    "When writing SQL queries, always use the run_id column to filter by the dbt_run_id from the context.",
    DB_SCHEMA_DESCRIPTION,
    "When presenting results, format them clearly using markdown tables when appropriate.",
    "If the user asks about errors, join dbt_test_results with dbt_error_details on both run_id and test_name to get full error information.",
    "Common analyses you can help with: summarizing failures by type/layer/domain, showing the most impactful errors, examining compiled SQL for specific failures, comparing failure patterns, and identifying recurring issues.",
    "Always use SELECT queries only. Never modify data (no INSERT, UPDATE, DELETE, DROP, etc.).",
]

# ---------------------------------------------------------------------------
# dbt-assistant Agent
# ---------------------------------------------------------------------------
# SQLTools needs a db_url to connect to the database
sql_db_url = get_db_url().replace("psycopg2", "psycopg")

dbt_assistant = Agent(
    name="dbt-assistant",
    model=MODEL,
    tools=[SQLTools(db_url=sql_db_url)],
    db=agent_db,
    add_history_to_context=True,
    num_history_runs=10,
    markdown=True,
    learning=True,
    instructions=AGENT_INSTRUCTIONS,
)

# ---------------------------------------------------------------------------
# FastAPI app + AgentOS (BYO FastAPI pattern)
# ---------------------------------------------------------------------------
fastapi_app = FastAPI(title="DBT Debug Agent")

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

fastapi_app.include_router(router)


@fastapi_app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok"}


# Integrate AgentOS into the existing FastAPI app
agent_os = AgentOS(agents=[dbt_assistant], base_app=fastapi_app)
app = agent_os.get_app()


if __name__ == "__main__":
    uvicorn.run("agent_os:app", host="0.0.0.0", port=7777, reload=True)
