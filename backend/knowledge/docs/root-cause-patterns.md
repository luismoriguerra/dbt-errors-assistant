# Known Root Cause Patterns

Patterns observed in this codebase that frequently cause test failures.
Use these patterns to accelerate diagnosis.

## Pattern 1: Stale Incremental Data

### Symptoms

- `relationships` test fails with moderate to high row count
- Failing values existed in the past but were renamed/removed
- Parent table currently contains the "correct" values

### Root Cause

Dimension attribute (name, status, type) was updated in the source system, but
incremental fact model only processes new rows. Historical rows retain the old
attribute value.

### Example

```
silver_fact_crowd_dev_activities.account_name = "Open Infrastructure Foundation"
_silver_dim_account_id_mapping.base_account_name = "Open Infrastructure Foundation DO NOT USE"

The account was renamed in Salesforce, but old fact rows still have the original name.
```

### Detection Query

```sql
-- Find values that exist in child but not in parent
SELECT DISTINCT child.column_name, MAX(child.activity_timestamp) as last_seen
FROM child_table child
LEFT JOIN parent_table parent ON child.column_name = parent.field
WHERE parent.field IS NULL
GROUP BY 1
ORDER BY 2 DESC;
```

### Fix Options

1. **Full refresh**: `dbt run --full-refresh -s model_name`
2. **Manual update**: Direct SQL UPDATE to align values
3. **Accept as warning**: Change test severity to `warn`

---

## Pattern 2: COALESCE Source Mismatch

### Symptoms

- `relationships` test fails
- Test references one table, but COALESCE uses multiple sources
- Secondary COALESCE source has different naming convention

### Root Cause

Column is computed via COALESCE from multiple tables:

```sql
COALESCE(table_a.name, table_b.name) AS final_name
```

Test validates against `table_a`, but some rows get their value from `table_b`,
which uses different names.

### Example

```sql
-- In silver_fact_crowd_dev_activities:
COALESCE(am.mapped_account_name, oa.mapped_account_name) AS account_name

-- Test validates:
- relationships:
    to: ref('_silver_dim_account_id_mapping')  -- Only checks am.*
    field: base_account_name

-- But some rows get account_name from oa.*, which isn't validated
```

### Detection Query

```sql
-- Identify which COALESCE branch provided the value
SELECT
    CASE
        WHEN am.mapped_account_name IS NOT NULL THEN 'mapping_table'
        WHEN oa.mapped_account_name IS NOT NULL THEN 'org_to_account'
        ELSE 'unknown'
    END as source,
    COUNT(*)
FROM fact_table f
LEFT JOIN mapping_table am ON ...
LEFT JOIN org_to_account oa ON ...
GROUP BY 1;
```

### Fix Options

1. **Add secondary test**: Validate against both COALESCE sources
2. **Align sources**: Ensure both tables use identical names
3. **Change test target**: Validate against the actual union of valid values

---

## Pattern 3: JOIN Fan-Out

### Symptoms

- `unique` test fails
- Duplicate count is exactly N× the expected
- Duplicates appeared after adding a new JOIN

### Root Cause

A JOIN produces multiple rows per input row because the join condition
doesn't uniquely identify rows in the joined table.

### Example

```sql
-- Intent: Get project info for each activity
SELECT a.*, p.*
FROM activities a
LEFT JOIN projects p ON a.project_slug = p.slug
-- But projects has multiple rows per slug (different versions/dates)
```

### Detection Query

```sql
-- Check for multiple matches per key
SELECT join_key, COUNT(*) as matches
FROM joined_table
GROUP BY 1 HAVING COUNT(*) > 1
LIMIT 10;
```

### Fix Options

1. **Add QUALIFY**: `QUALIFY ROW_NUMBER() OVER (PARTITION BY key ORDER BY date DESC) = 1`
2. **Fix join condition**: Add additional columns to make it unique
3. **Deduplicate joined table**: Pre-aggregate or filter the joined table

---

## Pattern 4: NULL Propagation

### Symptoms

- `not_null` test fails
- NULLs appear in computed columns
- Source data has no obvious NULLs

### Root Cause

A LEFT JOIN fails to match, producing NULL for all columns from the
right side of the join.

### Example

```sql
SELECT
    a.id,
    b.name  -- NULL when JOIN fails
FROM table_a a
LEFT JOIN table_b b ON a.key = b.key
-- If a.key has no match in b.key, b.name is NULL
```

### Detection Query

```sql
-- Count JOIN failures
SELECT
    COUNT(*) as total,
    SUM(CASE WHEN b.key IS NULL THEN 1 ELSE 0 END) as join_failures
FROM table_a a
LEFT JOIN table_b b ON a.key = b.key;
```

### Fix Options

1. **Add COALESCE**: `COALESCE(b.name, 'Unknown')`
2. **Make JOIN required**: Change to INNER JOIN if NULLs aren't valid
3. **Fix data**: Ensure dimension table has all required keys
4. **Filter test**: Add `where:` config to exclude known cases

---

## Pattern 5: Missing Dimension Records

### Symptoms

- `relationships` test fails
- Failing values are legitimate new values
- Values don't exist in dimension table at all

### Root Cause

New values were added in the source system but not yet present in the
dimension table. Common with:

- New enum values (status, type)
- New reference data (accounts, projects)
- Self-referential keys (parent_id before parent row exists)

### Detection Query

```sql
-- List missing dimension records
SELECT DISTINCT fact.foreign_key
FROM fact_table fact
LEFT JOIN dim_table dim ON fact.foreign_key = dim.primary_key
WHERE dim.primary_key IS NULL
LIMIT 20;
```

### Fix Options

1. **Update dimension model**: Add logic to include new values
2. **Refresh source**: Ensure dimension source data is up to date
3. **Add fallback**: Handle missing values with COALESCE/CASE
4. **Adjust test**: Add `where:` to exclude known pending values

---

## Pattern 6: Time Window Overlap

### Symptoms

- `unique` test fails in platinum layer
- Duplicates have same key but different `time_range_type`
- Or duplicates appear at time window boundaries

### Root Cause

Multiple time windows (7d, 30d, 90d, all_time) are computed and UNION'd
together, but the composite key doesn't include `time_range_type`, or
there's an off-by-one error at window boundaries.

### Example

```sql
-- Wrong: time_range_type not in GROUP BY
SELECT member_id, SUM(contributions) as total
FROM activities
GROUP BY member_id
-- Missing: time_range_type in GROUP BY and unique key
```

### Detection Query

```sql
-- Check for overlap
SELECT key_columns, time_range_type, COUNT(*) as cnt
FROM platinum_table
GROUP BY 1, 2 HAVING COUNT(*) > 1;
```

### Fix Options

1. **Add to composite key**: Include `time_range_type` in unique_key
2. **Add to GROUP BY**: Ensure all dimensions in SELECT are in GROUP BY
3. **Fix window logic**: Ensure BETWEEN conditions don't overlap

---

## Pattern 7: Orphaned Soft Deletes

### Symptoms

- `relationships` test fails
- Failing FK references records that were soft-deleted
- Parent table filters `WHERE is_deleted = FALSE`

### Root Cause

Parent dimension filters out soft-deleted records, but child fact table
still references them.

### Detection Query

```sql
-- Check if missing FKs are soft-deleted
SELECT dim.primary_key, dim.is_deleted
FROM dim_table dim
WHERE dim.primary_key IN (
    SELECT DISTINCT fact.foreign_key
    FROM fact_table fact
    LEFT JOIN dim_table dim ON fact.foreign_key = dim.primary_key
    WHERE dim.primary_key IS NULL
);
```

### Fix Options

1. **Include deleted in parent**: Remove soft-delete filter from dimension
2. **Filter in child**: Add `WHERE parent_id NOT IN (deleted_ids)` to fact
3. **Handle as NULL**: Set FK to NULL when parent is deleted
