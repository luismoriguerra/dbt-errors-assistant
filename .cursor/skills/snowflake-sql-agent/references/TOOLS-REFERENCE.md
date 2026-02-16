# Snowflake Tools -- Complete Implementation Reference

This document provides the full tool implementation patterns for a Snowflake SQL runner agent, including connection management, safety guards, serialization, and all four tool functions.

## Dependencies

```
snowflake-connector-python
cryptography               # Only needed for key-pair auth
```

## Imports

```python
import functools
import json
import logging
import os
import re
from contextlib import contextmanager
from functools import lru_cache
from typing import Optional

import snowflake.connector
from snowflake.connector.errors import DatabaseError, ProgrammingError
```

## Constants

```python
MAX_ROWS = 1000
PRODUCTION_DATABASE = "ANALYTICS"

BLOCKED_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|REPLACE|MERGE|GRANT|REVOKE|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)
```

## Error Handler Decorator

Wraps every tool function so exceptions become user-friendly strings instead of stack traces:

```python
def snowflake_error_handler(operation: str):
    """Decorator that wraps Snowflake tool functions with standard error handling."""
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
```

Usage: `@snowflake_error_handler("query execution")` above each tool function.

## Private Key Loader

Supports both encrypted (with passphrase) and unencrypted PEM keys for key-pair auth:

```python
def _get_private_key():
    """Load private key from file if configured.
    Returns DER-encoded bytes for snowflake-connector-python."""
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
```

## Connection Management

### Singleton Connection

```python
@lru_cache(maxsize=1)
def _get_snowflake_connection():
    """Create and return a cached Snowflake connection.
    Uses key-pair auth if PRIVATE_KEY_PATH is set, otherwise password."""
    if not SNOWFLAKE_ACCOUNT:
        raise RuntimeError(
            "SNOWFLAKE_ACCOUNT environment variable is not set."
        )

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
```

### Auto-Reconnect Wrapper

```python
def _get_connection():
    """Return a live Snowflake connection, reconnecting if needed."""
    try:
        conn = _get_snowflake_connection()
        conn.cursor().execute("SELECT 1")
        return conn
    except Exception:
        _get_snowflake_connection.cache_clear()
        return _get_snowflake_connection()
```

### Cursor Context Manager

```python
@contextmanager
def _cursor():
    """Yield a Snowflake cursor and close it automatically."""
    conn = _get_connection()
    cur = conn.cursor()
    try:
        yield cur
    finally:
        cur.close()
```

## Developer Schema Detection

Single source of truth for blocking dev/environment schemas:

```python
_DEV_PREFIXES = ("LF_", "DEV_", "STG_", "TEST_", "PR_", "CI_")

DEV_SCHEMA_PATTERN = re.compile(
    r"\b(ANALYTICS_DEV|LF_\w+|DEV_\w+|STG_\w+|TEST_\w+|PR_\w+|CI_\w+)\b",
    re.IGNORECASE,
)

def _is_dev_schema(name: str) -> bool:
    """Return True if name looks like a developer/environment schema."""
    return name.upper().startswith(_DEV_PREFIXES)

def _reject_dev_schema(schema_name: str) -> Optional[str]:
    """Return an error message if schema_name is a dev schema, else None."""
    if _is_dev_schema(schema_name):
        return (
            f"Error: '{schema_name}' is a developer/environment schema. "
            "Only production schemas are allowed."
        )
    return None
```

## Serialization Helper

```python
def _serialize_cell(cell):
    """Convert a cell value to JSON-serializable format."""
    if cell is None:
        return None
    if isinstance(cell, (str, int, float, bool)):
        return cell
    return str(cell)
```

## Tool Functions

### snowflake_run_query

Executes a read-only SELECT query with full safety validation:

```python
@snowflake_error_handler("query execution")
def snowflake_run_query(sql: str) -> str:
    """Execute a read-only SQL query against the Snowflake warehouse.

    Only SELECT statements are allowed. DDL/DML will be rejected.
    Results are capped at 1000 rows and returned as JSON.

    Args:
        sql: A valid SQL SELECT statement.

    Returns:
        JSON string with columns, data rows, and row_count, or an error message.
    """
    stripped = sql.strip().rstrip(";").strip()

    # Safety: reject DDL/DML
    if BLOCKED_KEYWORDS.search(stripped):
        return (
            "Blocked: Only SELECT statements are allowed. "
            "DDL/DML operations are not permitted."
        )

    # Safety: reject developer schemas
    dev_match = DEV_SCHEMA_PATTERN.search(stripped)
    if dev_match:
        matched = dev_match.group(1)
        return (
            f"Blocked: Query contains developer reference '{matched}'. "
            "Only production schemas are allowed."
        )

    # Safety: enforce LIMIT
    if not re.search(r"\bLIMIT\b", stripped, re.IGNORECASE):
        sql = f"{stripped}\nLIMIT {MAX_ROWS}"

    with _cursor() as cur:
        cur.execute(sql)
        columns = [desc[0] for desc in cur.description] if cur.description else []
        rows = cur.fetchall()
        data = [
            {col: _serialize_cell(cell) for col, cell in zip(columns, row)}
            for row in rows
        ]
        result = {"columns": columns, "data": data, "row_count": len(data)}
        return json.dumps(result, indent=2)
```

### snowflake_list_schemas

```python
@snowflake_error_handler("schema listing")
def snowflake_list_schemas() -> str:
    """List all production schemas in the database.
    Developer schemas (LF_*, DEV_*, etc.) are filtered out.

    Returns:
        Formatted list of schema names, or an error message.
    """
    with _cursor() as cur:
        cur.execute(f"SHOW SCHEMAS IN DATABASE {PRODUCTION_DATABASE}")
        all_schemas = [row[1] for row in cur.fetchall()]
        schemas = [s for s in all_schemas if not _is_dev_schema(s)]

        if not schemas:
            return f"No production schemas found in database {PRODUCTION_DATABASE}."

        header = f"Production schemas in {PRODUCTION_DATABASE} ({len(schemas)} total):\n"
        return header + "\n".join(f"  - {s}" for s in sorted(schemas))
```

### snowflake_list_tables

```python
@snowflake_error_handler("table listing")
def snowflake_list_tables(schema_name: str) -> str:
    """List all tables and views in a specific schema.

    Args:
        schema_name: Production schema name (dev schemas rejected).

    Returns:
        Formatted list of table/view names with row counts.
    """
    rejection = _reject_dev_schema(schema_name)
    if rejection:
        return rejection

    with _cursor() as cur:
        cur.execute(f"SHOW TABLES IN {PRODUCTION_DATABASE}.{schema_name}")
        tables = [(row[1], row[5]) for row in cur.fetchall()]

        cur.execute(f"SHOW VIEWS IN {PRODUCTION_DATABASE}.{schema_name}")
        views = [(row[1], "view") for row in cur.fetchall()]

        all_objects = tables + views
        if not all_objects:
            return f"No tables or views found in {PRODUCTION_DATABASE}.{schema_name}."

        header = f"Tables/Views in {PRODUCTION_DATABASE}.{schema_name} ({len(all_objects)} total):\n"
        lines = [f"  - {name}  (rows: {info})" for name, info in sorted(all_objects, key=lambda x: x[0])]
        return header + "\n".join(lines)
```

### snowflake_describe_table

```python
@snowflake_error_handler("table description")
def snowflake_describe_table(schema_name: str, table_name: str) -> str:
    """Describe the columns of a specific table.

    Args:
        schema_name: Production schema name (dev schemas rejected).
        table_name: The table name.

    Returns:
        Formatted column listing with name, type, nullable, and comment.
    """
    rejection = _reject_dev_schema(schema_name)
    if rejection:
        return rejection

    with _cursor() as cur:
        cur.execute(f"DESCRIBE TABLE {PRODUCTION_DATABASE}.{schema_name}.{table_name}")
        columns = cur.fetchall()

        if not columns:
            return f"No columns found for {PRODUCTION_DATABASE}.{schema_name}.{table_name}."

        header = f"Columns in {PRODUCTION_DATABASE}.{schema_name}.{table_name}:\n"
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
```

## Factory Function

```python
def build_snowflake_tools() -> list:
    """Return the list of Snowflake tool functions for the agent."""
    return [
        snowflake_run_query,
        snowflake_list_schemas,
        snowflake_list_tables,
        snowflake_describe_table,
    ]
```

## Safety Checklist

Before shipping a Snowflake agent, verify:

- [ ] All tools decorated with `@snowflake_error_handler`
- [ ] `BLOCKED_KEYWORDS` regex rejects DDL/DML
- [ ] Dev schema pattern blocks non-production schemas
- [ ] `MAX_ROWS` LIMIT enforced when missing
- [ ] All tools return strings (JSON or formatted text), never raw objects
- [ ] Connection uses `@lru_cache` with reconnect wrapper
- [ ] Credentials loaded from environment variables, not hardcoded
- [ ] Private key loader handles both encrypted and unencrypted keys
- [ ] `_serialize_cell` handles dates, decimals, and other non-primitive types
