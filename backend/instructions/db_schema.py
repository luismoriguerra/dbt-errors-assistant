"""
Database schema description for inclusion in agent instructions.

Separated from behavioral instructions so schema documentation can be
maintained independently and reused across agents.
"""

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
