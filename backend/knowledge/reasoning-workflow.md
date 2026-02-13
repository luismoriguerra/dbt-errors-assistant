# Reasoning Workflow

The step-by-step reasoning process an agent should follow when debugging
dbt test failures.

## Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DEBUGGING WORKFLOW                          │
│                                                                     │
│   ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐        │
│   │ IDENTIFY│───►│  READ   │───►│  TRACE  │───►│  QUERY  │        │
│   │  TEST   │    │  DEFS   │    │ COLUMN  │    │  DATA   │        │
│   └─────────┘    └─────────┘    └─────────┘    └─────────┘        │
│                                                       │            │
│                                                       ▼            │
│                                        ┌─────────────────────────┐ │
│                                        │   DIAGNOSE & PROPOSE   │ │
│                                        └─────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

## Phase 1: Identify the Test

**Goal**: Extract structured information about the failing test.

### Inputs

- Raw dbt log file or error message from user

### Actions

1. Parse the log to extract:
   - Test name (full unique identifier)
   - Model name being tested
   - Test type (not_null, unique, relationships, etc.)
   - Failure count (number of failing rows)
   - Data layer (bronze, silver, gold, platinum)

2. If using `dbt_log_parser.py`:

```bash
python dbt_log_parser.py /path/to/log.log --db /tmp/dbt.db
python dbt_log_parser.py --db /tmp/dbt.db --sql "SELECT * FROM test_results WHERE status = 'FAIL'"
```

### Outputs

```yaml
test_name: "relationships_silver_fact_crowd_dev_activities_account_name__base_account_name__ref__silver_dim_account_id_mapping_"
model_name: "silver_fact_crowd_dev_activities"
test_type: "relationships"
failure_count: 64452
data_layer: "silver"
```

## Phase 2: Read Test Definition

**Goal**: Understand exactly what the test validates.

### Inputs

- Model name from Phase 1
- Test type from Phase 1

### Actions

1. Find the test YAML file:

```
# Pattern
models/<layer>/<type>/*_tests.yml

# Search command
glob: models/**/*_tests.yml containing model_name
```

2. Read the test definition and extract:
   - Column being tested
   - Test configuration (to, field, where, severity)
   - Any custom arguments

### Outputs

```yaml
column: "account_name"
test_type: "relationships"
config:
  to: "ref('_silver_dim_account_id_mapping')"
  field: "base_account_name"
  severity: "error"
```

## Phase 3: Trace the Column

**Goal**: Understand how the tested column is computed.

### Inputs

- Model name from Phase 1
- Column name from Phase 2
- For relationships tests: parent table name

### Actions

1. Find and read the model SQL file:

```
# Pattern
models/<layer>/<type>/<model_name>.sql
```

2. Locate the column in the SELECT clause

3. Trace backwards through CTEs to understand:
   - Source table(s) the column comes from
   - Transformations applied (COALESCE, CASE, etc.)
   - JOIN conditions that affect the column
   - For relationships: both child and parent models

4. Document the column lineage:

```
Column: account_name
  └─ COALESCE(
       am.mapped_account_name    ← _silver_dim_account_id_mapping
       oa.mapped_account_name    ← _silver_dim_cdev_org_to_account_id
     )
```

5. For incremental models, note the incremental filter:

```
{% if is_incremental() %}
WHERE ingestion_timestamp >= (SELECT MAX(...) FROM {{ this }})
{% endif %}
```

### Decision Point

Based on column lineage, form initial hypotheses:

| Observation | Hypothesis |
|---|---|
| Column uses COALESCE with multiple sources | Mismatch between sources |
| Column comes from LEFT JOIN | JOIN failure causing NULLs |
| Model is incremental | Stale data from past runs |
| Column is computed via CASE | Logic gap in CASE conditions |

## Phase 4: Query the Data

**Goal**: Use Snowflake queries to test hypotheses and quantify the problem.

### Inputs

- Column lineage from Phase 3
- Initial hypotheses
- Table names from model SQL

### Actions

1. **Quantify the gap** (always run first):

```sql
-- For relationships tests
SELECT COUNT(*) as failing_rows
FROM child_table c
WHERE c.column NOT IN (SELECT p.field FROM parent_table p WHERE p.field IS NOT NULL)
  AND c.column IS NOT NULL;
```

2. **Identify failing values**:

```sql
SELECT column, COUNT(*) as row_count
FROM child_table
WHERE column NOT IN (SELECT field FROM parent_table)
GROUP BY 1 ORDER BY 2 DESC
LIMIT 20;
```

3. **Test specific hypothesis** (varies by hypothesis):

```sql
-- Hypothesis: Stale incremental data
SELECT
    c.column as failing_value,
    MAX(c.created_at) as last_activity_date,
    p.current_value
FROM child_table c
LEFT JOIN parent_table p ON c.id = p.id
WHERE c.column NOT IN (SELECT field FROM parent_table)
GROUP BY 1, 3
LIMIT 10;
```

4. **Drill down** for confirmation:

```sql
-- Get sample rows for manual inspection
SELECT * FROM child_table
WHERE column = '<specific_failing_value>'
LIMIT 5;
```

### Iteration

If hypothesis is refuted:

1. Update understanding based on query results
2. Form new hypothesis
3. Design and run new query
4. Repeat until root cause is identified

**Max iterations**: 5 query rounds before escalating or requesting help.

## Phase 5: Diagnose Root Cause

**Goal**: Categorize the root cause and assess impact.

### Inputs

- Query results from Phase 4
- Column lineage from Phase 3

### Root Cause Categories

| Category | Description | Typical Fix |
|---|---|---|
| `SOURCE_DATA_QUALITY` | Issue originates in source system | Fix at source or add COALESCE |
| `STALE_INCREMENTAL` | Old rows have outdated dimension values | Full refresh |
| `MAPPING_GAP` | Value not covered by mapping logic | Extend mapping |
| `JOIN_FAILURE` | JOIN condition doesn't match | Fix join or add fallback |
| `LOGIC_ERROR` | Bug in transformation logic | Fix SQL logic |
| `TEST_MISCONFIGURATION` | Test definition is incorrect | Update test YAML |

### Impact Assessment

- **Row count**: How many rows affected?
- **Percentage**: What % of total rows?
- **Recency**: Are these old rows or recent?
- **Business impact**: Critical reports affected?

### Output

```yaml
root_cause:
  category: "STALE_INCREMENTAL"
  description: "Account names were renamed in Salesforce, but incremental model retains old values for historical rows"
  evidence:
    - "64,452 rows have old account names"
    - "All rows dated before 2024-11-15"
    - "Salesforce accounts were renamed on 2024-11-14"

impact:
  row_count: 64452
  percentage: "2.3% of total rows"
  affected_accounts: ["Open Infrastructure Foundation", "CNCF Legacy"]
```

## Phase 6: Propose Fixes

**Goal**: Recommend actionable fixes with trade-offs.

### Fix Option Template

For each viable fix:

```yaml
option_number: 1
name: "Full Refresh"
description: "Rebuild the entire table from scratch"
command: "dbt run --full-refresh -s silver_fact_crowd_dev_activities"
pros:
  - "Completely resolves stale data"
  - "No code changes required"
cons:
  - "Takes 30+ minutes to run"
  - "May impact downstream queries during rebuild"
risk: "Low"
recommended: true
```

### Common Fix Categories

1. **Operational fixes** (no code change):
   - Full refresh
   - Manual data update
   - Re-run upstream models

2. **Model fixes** (code change):
   - Add COALESCE/fallback
   - Fix JOIN condition
   - Add deduplication

3. **Test fixes** (test config change):
   - Change severity to warn
   - Add where clause to exclude known cases
   - Adjust accepted_values list

4. **Source fixes** (external):
   - Contact source system owner
   - Document as known data quality issue
   - Create data cleaning pipeline

### Output Format

```yaml
recommended_fix:
  option: 1
  name: "Full Refresh"
  rationale: "Quickest path to resolution with lowest risk"

alternative_fixes:
  - option: 2
    name: "Manual SQL Update"
    rationale: "If full refresh is too slow"
```

## Decision Tree Summary

```
START: Test failure identified
    │
    ├── Is it a relationships test?
    │   ├── Yes → Trace FK column lineage
    │   │         Query for missing values in parent
    │   │         └── Values exist with different name? → STALE_INCREMENTAL
    │   │         └── Values never existed? → MAPPING_GAP or SOURCE_DATA_QUALITY
    │   └── No → Continue
    │
    ├── Is it a unique test?
    │   ├── Yes → Find duplicate keys
    │   │         Check for JOIN fan-out
    │   │         └── Fan-out detected? → Add QUALIFY ROW_NUMBER()
    │   │         └── Source duplicates? → Deduplicate in bronze
    │   └── No → Continue
    │
    ├── Is it a not_null test?
    │   ├── Yes → Count NULLs
    │   │         Check if from JOIN failure
    │   │         └── JOIN failure? → Fix join or add COALESCE
    │   │         └── Source NULLs? → Add COALESCE or filter
    │   └── No → Continue
    │
    └── Other test type
        └── Follow test-type-patterns.md for that type
```
