<!-- Copyright The Linux Foundation and each contributor to LFX. -->
<!-- SPDX-License-Identifier: MIT -->

# dbt Log Parser

A Python CLI tool that parses dbt build/test log files, extracts and
categorizes all test results, and produces grouped error reports. Supports
console output, JSON, CSV, and SQLite storage for cross-run trend analysis.

## Why

dbt produces verbose log output -- a single run can generate 10,000+ lines with
thousands of test results buried in the noise. Triaging a failed dbt Cloud job
means scrolling through all of that to find the 40-50 failures, then mentally
grouping them to understand the scope.

This tool does that automatically: it extracts every test result, classifies
each by test type (not_null, unique, etc.), data layer (bronze/silver/gold/
platinum), and domain (organization_dashboard, fact, dim, etc.), then presents
grouped summaries so you can triage in seconds.

## Quick Start

```bash
# 1. View categorized error report in the console
python tools/dbt-log-parser/dbt_log_parser.py /path/to/console_output.log

# 2. Import into SQLite for querying
python tools/dbt-log-parser/dbt_log_parser.py /path/to/console_output.log --db dbt_tests.db

# 3. Query the errors
python tools/dbt-log-parser/dbt_log_parser.py --db dbt_tests.db --query top-failures
```

## Installation

No extra installation needed. The tool uses Python standard library modules
(`sqlite3`, `re`, `argparse`, `json`, `csv`) plus `rich` for pretty console
output, which is already in the project's `requirements.txt`.

If `rich` is not available, the tool falls back to plain text output.

## Usage

```
usage: dbt_log_parser [-h] [--json] [--csv] [-o OUTPUT] [--db DB]
                      [--query QUERY] [--sql SQL] [--list-queries]
                      [log_file]
```

### Arguments

| Argument | Description |
|---|---|
| `log_file` | Path to a dbt log file to parse (required for parsing, optional for query-only mode) |
| `--json` | Output results as JSON |
| `--csv` | Output failing/warning tests as CSV |
| `-o`, `--output` | Write output to a file instead of stdout |
| `--db DB_PATH` | SQLite database path -- imports log data and/or runs queries |
| `--query NAME` | Run a built-in query against the SQLite database |
| `--sql "SQL"` | Run raw SQL against the SQLite database |
| `--list-queries` | List all available built-in queries |

### Modes of Operation

1. **Console report** (default): Parse a log file and print grouped error
   tables to the terminal.
2. **JSON export**: `--json` outputs the full structured report.
3. **CSV export**: `--csv` outputs all failures and warnings as CSV rows.
4. **SQLite import**: `--db` stores parsed results in a SQLite database.
5. **Query mode**: `--db` with `--query` or `--sql` runs queries against an
   existing database (no log file needed).

## Examples

### Triage a failed dbt Cloud job

```bash
# Download the log from dbt Cloud, then:
python tools/dbt-log-parser/dbt_log_parser.py console_output.log
```

This prints:
- Run summary (pass/fail/warn/error counts, duration)
- Errors grouped by test type
- Errors grouped by data layer (bronze/silver/gold/platinum)
- Errors grouped by domain (organization_dashboard, fact, dim, etc.)
- Top 20 failures ranked by failing row count
- Detailed list of every failing test with source file paths
- Warning summary

### Track error trends across nightly runs

```bash
# Import each night's log
python tools/dbt-log-parser/dbt_log_parser.py monday.log --db dbt_tests.db
python tools/dbt-log-parser/dbt_log_parser.py tuesday.log --db dbt_tests.db
python tools/dbt-log-parser/dbt_log_parser.py wednesday.log --db dbt_tests.db

# See how errors changed over time
python tools/dbt-log-parser/dbt_log_parser.py --db dbt_tests.db --query trend
```

### Find new regressions after a model change

```bash
# After importing the latest run:
python tools/dbt-log-parser/dbt_log_parser.py --db dbt_tests.db --query new-errors
```

This shows errors that appeared in the latest run but were not present in the
previous run -- likely caused by recent changes.

### Find resolved errors

```bash
python tools/dbt-log-parser/dbt_log_parser.py --db dbt_tests.db --query resolved
```

Shows tests that were failing in the previous run and are now passing.

### Export failing tests to CSV for a Jira ticket

```bash
python tools/dbt-log-parser/dbt_log_parser.py console_output.log --csv -o failures.csv
```

### Run ad-hoc SQL queries

```bash
python tools/dbt-log-parser/dbt_log_parser.py --db dbt_tests.db \
  --sql "SELECT test_name, failure_count FROM test_results WHERE data_layer='gold' AND status='FAIL' ORDER BY failure_count DESC"
```

## Built-in Queries Reference

Use `--list-queries` to see all available queries. Use `--query NAME` to run
one.

| Name | Description | When to Use |
|---|---|---|
| `summary` | Run summary for all imported runs | Overview of each dbt run |
| `errors-by-type` | Errors grouped by test type | Understand what kinds of tests are failing |
| `errors-by-layer` | Errors grouped by data layer | See which layer (bronze/silver/gold/platinum) has the most issues |
| `errors-by-domain` | Errors grouped by domain area | Identify which functional areas need attention |
| `top-failures` | Tests with the most failing rows (top 20) | Prioritize by data quality severity |
| `all-errors` | Full list of every failing test with details | Complete error inventory |
| `warnings` | All warnings from latest run | Review non-blocking issues |
| `new-errors` | Errors in latest run not present in previous | Catch regressions |
| `resolved` | Errors from previous run that now pass | Track fixes |
| `trend` | Error count trend across runs | Monitor data quality over time |
| `worsening` | Tests whose failure count is increasing | Identify deteriorating data quality |
| `model-health` | Pass rate per model (failing models only) | Find the unhealthiest models |
| `slowest-tests` | Longest-running tests (top 20) | Performance investigation |
| `layer-summary` | Full pass/fail/warn/error breakdown per layer | Layer-level health dashboard |

## Database Schema

The SQLite database uses three tables:

```mermaid
erDiagram
    runs ||--o{ test_results : "has many"
    runs ||--o{ error_details : "has many"

    runs {
        int run_id PK
        text log_file
        text run_timestamp
        text dbt_target
        int total_models
        int total_tests
        int total_pass
        int total_fail
        int total_warn
        int total_error
        int total_skip
        real execution_secs
        text imported_at
    }

    test_results {
        int result_id PK
        int run_id FK
        text test_name
        text status
        int failure_count
        real duration_secs
        text test_type
        text data_layer
        text domain
        text model_name
        int sequence_num
        text timestamp
    }

    error_details {
        int detail_id PK
        int run_id FK
        text test_name
        text severity
        text source_file
        int failure_count
        text failure_config
        text compiled_sql
        text error_message
    }
```

### Table: `runs`

One row per imported log file. Stores run-level totals and metadata.

### Table: `test_results`

One row per test execution (PASS, FAIL, WARN, or ERROR). This is the main
query table with all classification columns.

### Table: `error_details`

Enriched information from the error summary section at the end of the log.
Contains the source YAML/SQL file path, compiled SQL path, and error messages
for unit test parsing errors. Joined to `test_results` via `run_id` and
`test_name`.

## Test Classification

### Test Type

Derived from the test name prefix:

| Prefix | Classification |
|---|---|
| `not_null_*` | `not_null` |
| `unique_*` | `unique` |
| `accepted_values_*` | `accepted_values` |
| `relationships_*` | `relationships` |
| `dbt_utils_unique_combination_of_columns_*` | `unique_combination` |
| `dbt_utils_not_empty_string_*` | `not_empty_string` |
| `dbt_utils_relationships_where_*` | `relationships_where` |
| `compare_model_counts_*` | `compare_model_counts` |
| `model::test_name` (contains `::`) | `unit_test` |
| Everything else | `custom` |

### Data Layer

Derived from the test name or source file path. Matches the first occurrence
of `bronze`, `silver`, `gold`, or `platinum`. Falls back to `other`.

### Domain

Derived from the source file path subdirectory (e.g.,
`models/gold/organization_dashboard/...` yields `organization_dashboard`).
Falls back to heuristic matching against the test name.

## Contributing

### Adding a new built-in query

Add an entry to the `BUILT_IN_QUERIES` dictionary in `dbt_log_parser.py`:

```python
BUILT_IN_QUERIES["my-query"] = (
    "Description of the query",
    """
    SELECT ... FROM test_results WHERE ...;
    """,
)
```

### Adding a new test type classifier

Add a tuple to `_TEST_TYPE_PREFIXES` in `dbt_log_parser.py`. The list is
checked in order, so put longer/more-specific prefixes first:

```python
_TEST_TYPE_PREFIXES = [
    ("my_custom_test_prefix", "my_label"),
    # ... existing entries ...
]
```
