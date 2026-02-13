"""
Snowflake tools for querying the Analytics warehouse.

Provides tools that let the agent generate and execute read-only SQL queries
against Snowflake to review data produced by dbt models.
"""

import functools
import json
import logging
import os
import re
from functools import lru_cache

import snowflake.connector
from snowflake.connector.errors import DatabaseError, ProgrammingError

from config import (
    SNOWFLAKE_ACCOUNT,
    SNOWFLAKE_DATABASE,
    SNOWFLAKE_PASSWORD,
    SNOWFLAKE_PRIVATE_KEY_PATH,
    SNOWFLAKE_ROLE,
    SNOWFLAKE_SCHEMA,
    SNOWFLAKE_USER,
    SNOWFLAKE_WAREHOUSE,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_ROWS = 1000
BLOCKED_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|REPLACE|MERGE|GRANT|REVOKE|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Error-handling decorator
# ---------------------------------------------------------------------------


def snowflake_error_handler(operation: str):
    """Decorator that wraps Snowflake tool functions with standard error handling.

    Catches ProgrammingError, DatabaseError, and general exceptions, logs them,
    and returns a user-friendly error string instead of raising.
    """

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


# ---------------------------------------------------------------------------
# Private-key loader
# ---------------------------------------------------------------------------


def _get_private_key():
    """Load private key from file if configured.

    Supports both encrypted (with passphrase) and unencrypted PEM keys.
    Returns DER-encoded bytes suitable for snowflake-connector-python.
    """
    if not SNOWFLAKE_PRIVATE_KEY_PATH or not os.path.exists(SNOWFLAKE_PRIVATE_KEY_PATH):
        return None

    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives import serialization

    passphrase = os.getenv("PRIVATE_KEY_PASSPHRASE", "")
    passphrase_bytes = passphrase.encode() if passphrase else None

    with open(SNOWFLAKE_PRIVATE_KEY_PATH, "rb") as key_file:
        private_key = serialization.load_pem_private_key(
            key_file.read(),
            password=passphrase_bytes,
            backend=default_backend(),
        )

    return private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


# ---------------------------------------------------------------------------
# Snowflake connection (singleton)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _get_snowflake_connection():
    """Create and return a cached Snowflake connection.

    Uses key-pair auth if PRIVATE_KEY_PATH is set, otherwise falls back
    to password authentication.
    """
    if not SNOWFLAKE_ACCOUNT:
        raise RuntimeError(
            "SNOWFLAKE_ACCOUNT environment variable is not set. "
            "A Snowflake account identifier is required."
        )

    conn_params = {
        "account": SNOWFLAKE_ACCOUNT,
        "user": SNOWFLAKE_USER,
        "role": SNOWFLAKE_ROLE,
        "database": SNOWFLAKE_DATABASE,
        "warehouse": SNOWFLAKE_WAREHOUSE,
        "schema": SNOWFLAKE_SCHEMA,
    }

    # Try key-pair authentication first
    private_key = _get_private_key()
    if private_key:
        conn_params["private_key"] = private_key
    else:
        conn_params["password"] = SNOWFLAKE_PASSWORD

    return snowflake.connector.connect(**conn_params)


def _get_connection():
    """Return a live Snowflake connection, reconnecting if needed."""
    try:
        conn = _get_snowflake_connection()
        # Verify the connection is still alive
        conn.cursor().execute("SELECT 1")
        return conn
    except Exception:
        # Clear cache and reconnect
        _get_snowflake_connection.cache_clear()
        return _get_snowflake_connection()


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------


def _serialize_cell(cell):
    """Convert a cell value to JSON-serializable format."""
    if cell is None:
        return None
    if isinstance(cell, (str, int, float, bool)):
        return cell
    # Handle dates, decimals, and other non-primitive types
    return str(cell)


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------


@snowflake_error_handler("query execution")
def snowflake_run_query(sql: str) -> str:
    """Execute a read-only SQL query against the Snowflake Analytics warehouse.

    Use this tool to run SELECT queries that inspect data produced by dbt models.
    Only SELECT statements are allowed -- DDL/DML (INSERT, UPDATE, DELETE, DROP,
    CREATE, ALTER, etc.) will be rejected.

    Results are capped at 1000 rows and returned as JSON with columns and data.

    Args:
        sql: A valid SQL SELECT statement to execute against the ANALYTICS database.

    Returns:
        A JSON string with columns, data rows, and row_count, or an error message.
    """
    # Safety: reject non-SELECT statements
    stripped = sql.strip().rstrip(";").strip()
    if BLOCKED_KEYWORDS.search(stripped):
        return (
            "Blocked: Only SELECT statements are allowed. "
            "DDL/DML operations (INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, etc.) are not permitted."
        )

    # Safety: enforce LIMIT if not present
    if not re.search(r"\bLIMIT\b", stripped, re.IGNORECASE):
        sql = f"{stripped}\nLIMIT {MAX_ROWS}"

    conn = _get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(sql)

        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows = cursor.fetchall()

        data = [
            {col: _serialize_cell(cell) for col, cell in zip(columns, row)}
            for row in rows
        ]

        result = {
            "columns": columns,
            "data": data,
            "row_count": len(data),
        }
        return json.dumps(result, indent=2)
    finally:
        cursor.close()


@snowflake_error_handler("schema listing")
def snowflake_list_schemas() -> str:
    """List all schemas in the ANALYTICS database.

    Use this tool to discover available schemas (e.g. bronze_*, silver_dim,
    gold_organization_dashboard, platinum_*) so you can find the right tables
    to query.

    Returns:
        A formatted list of schema names, or an error message.
    """
    conn = _get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"SHOW SCHEMAS IN DATABASE {SNOWFLAKE_DATABASE}")
        schemas = [row[1] for row in cursor.fetchall()]  # Column 1 is schema name

        if not schemas:
            return f"No schemas found in database {SNOWFLAKE_DATABASE}."

        header = f"Schemas in {SNOWFLAKE_DATABASE} ({len(schemas)} total):\n"
        return header + "\n".join(f"  - {s}" for s in sorted(schemas))
    finally:
        cursor.close()


@snowflake_error_handler("table listing")
def snowflake_list_tables(schema_name: str) -> str:
    """List all tables and views in a specific schema.

    Use this tool to discover the tables available in a schema before querying.
    Helps choose the right table for a question.

    Args:
        schema_name: The schema name (e.g. 'gold_organization_dashboard', 'silver_dim', 'platinum_lfx_one').

    Returns:
        A formatted list of table/view names with row counts, or an error message.
    """
    conn = _get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"SHOW TABLES IN {SNOWFLAKE_DATABASE}.{schema_name}")
        tables = [(row[1], row[5]) for row in cursor.fetchall()]  # name, row_count

        cursor.execute(f"SHOW VIEWS IN {SNOWFLAKE_DATABASE}.{schema_name}")
        views = [(row[1], "view") for row in cursor.fetchall()]

        all_objects = tables + views

        if not all_objects:
            return f"No tables or views found in {SNOWFLAKE_DATABASE}.{schema_name}."

        header = f"Tables/Views in {SNOWFLAKE_DATABASE}.{schema_name} ({len(all_objects)} total):\n"
        lines = []
        for name, info in sorted(all_objects, key=lambda x: x[0]):
            lines.append(f"  - {name}  (rows: {info})")

        return header + "\n".join(lines)
    finally:
        cursor.close()


@snowflake_error_handler("table description")
def snowflake_describe_table(schema_name: str, table_name: str) -> str:
    """Describe the columns of a specific table, showing column names, types, and comments.

    Use this tool to understand the structure of a table before building a query.
    This helps you know which columns are available, their data types, and what
    they represent.

    Args:
        schema_name: The schema name (e.g. 'gold_organization_dashboard').
        table_name: The table name (e.g. 'CODE_CONTRIBUTIONS').

    Returns:
        A formatted column listing with name, type, nullable, and comment info.
    """
    conn = _get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"DESCRIBE TABLE {SNOWFLAKE_DATABASE}.{schema_name}.{table_name}")
        columns = cursor.fetchall()

        if not columns:
            return f"No columns found for {SNOWFLAKE_DATABASE}.{schema_name}.{table_name}."

        header = f"Columns in {SNOWFLAKE_DATABASE}.{schema_name}.{table_name}:\n"
        lines = []
        for col in columns:
            name = col[0]
            col_type = col[1]
            nullable = "nullable" if col[3] == "Y" else "not null"
            comment = col[8] if len(col) > 8 and col[8] else ""
            detail = f"  - {name}  ({col_type}, {nullable})"
            if comment:
                detail += f"  -- {comment}"
            lines.append(detail)

        return header + "\n".join(lines)
    finally:
        cursor.close()


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def build_snowflake_tools() -> list:
    """Return the list of Snowflake tool functions for the snowflake-agent."""
    return [
        snowflake_run_query,
        snowflake_list_schemas,
        snowflake_list_tables,
        snowflake_describe_table,
    ]
