# Test Type Investigation Patterns

For each test type, this document describes what the test validates, common
failure causes, and the investigation approach.

## relationships / relationships_where

### What It Validates

Every value in the child column exists in the parent table's reference field.

```yaml
- relationships:
    arguments:
      to: ref('parent_table')
      field: parent_field
```

Equivalent to:

```sql
SELECT child.column
FROM child_table child
WHERE child.column IS NOT NULL
  AND child.column NOT IN (
    SELECT parent.field FROM parent_table parent WHERE parent.field IS NOT NULL
  )
-- Test passes if 0 rows returned
```

### Common Failure Causes

1. **Missing dimension records**: New values in fact not yet in dimension
2. **Stale incremental data**: Dimension value renamed, fact has old value
3. **COALESCE fallback mismatch**: Fallback source uses different naming
4. **Mapping gap**: Entity not covered by mapping logic

### Investigation Steps

1. **Count the gap**:

```sql
SELECT COUNT(DISTINCT child.column) as missing_values
FROM child_table child
WHERE child.column NOT IN (SELECT parent.field FROM parent_table parent);
```

2. **List the missing values**:

```sql
SELECT child.column, COUNT(*) as rows
FROM child_table child
WHERE child.column NOT IN (SELECT parent.field FROM parent_table parent)
GROUP BY 1 ORDER BY 2 DESC LIMIT 20;
```

3. **Check if value exists with different name** (for ID-based FKs):

```sql
SELECT parent.id, parent.field as current_name
FROM parent_table parent
WHERE parent.id = '<id_of_failing_row>';
```

4. **Read both models**: Understand how child.column is computed and how
   parent.field is populated.

### Fix Patterns

| Cause | Fix |
|---|---|
| Missing dimension | Update dimension model to include new values |
| Stale incremental | Full refresh of fact model |
| COALESCE mismatch | Align sources or adjust test reference |
| Mapping gap | Extend mapping logic |

---

## unique / unique_combination_of_columns

### What It Validates

No duplicate values in the specified column(s).

```yaml
- unique  # Single column
- dbt_utils.unique_combination_of_columns:
    arguments:
      combination_of_columns: ['col1', 'col2']
```

### Common Failure Causes

1. **JOIN fan-out**: A JOIN produces more rows than expected
2. **Missing deduplication**: No QUALIFY ROW_NUMBER() to pick one row
3. **Grain mismatch**: GROUP BY missing columns that define the grain
4. **Source duplicates**: Upstream data has duplicate records

### Investigation Steps

1. **Find duplicates**:

```sql
SELECT key_column, COUNT(*) as cnt
FROM table_name
GROUP BY 1 HAVING cnt > 1
ORDER BY cnt DESC LIMIT 20;
```

2. **Inspect a specific duplicate**:

```sql
SELECT * FROM table_name WHERE key_column = '<duplicate_value>';
```

3. **Check for JOIN fan-out**:

```sql
-- Compare row counts before/after join
SELECT 'before' as stage, COUNT(*) FROM left_table
UNION ALL
SELECT 'after' as stage, COUNT(*)
FROM left_table a LEFT JOIN right_table b ON a.key = b.key;
```

4. **Check source for duplicates**:

```sql
SELECT key, COUNT(*) FROM source_table GROUP BY 1 HAVING COUNT(*) > 1;
```

### Fix Patterns

| Cause | Fix |
|---|---|
| JOIN fan-out | Add QUALIFY ROW_NUMBER() after join |
| Missing deduplication | Add deduplication in CTE or final SELECT |
| Grain mismatch | Add missing columns to GROUP BY |
| Source duplicates | Deduplicate in bronze or silver |

---

## not_null

### What It Validates

Column has no NULL values.

```yaml
- not_null
```

### Common Failure Causes

1. **Source data issue**: NULL values in source system
2. **LEFT JOIN key mismatch**: Join fails, produces NULL
3. **COALESCE exhausted**: All fallback options are NULL
4. **Conditional population**: Column only set under certain conditions

### Investigation Steps

1. **Count NULLs**:

```sql
SELECT COUNT(*) - COUNT(column) as null_count FROM table_name;
```

2. **Determine NULL source** (LEFT JOIN check):

```sql
SELECT
    CASE WHEN joined.key IS NULL THEN 'join_failed' ELSE 'source_null' END as cause,
    COUNT(*)
FROM main_table m
LEFT JOIN joined_table joined ON m.key = joined.key
WHERE m.column IS NULL
GROUP BY 1;
```

3. **Check source table**:

```sql
SELECT COUNT(*) - COUNT(column) as source_nulls FROM source_table;
```

4. **Find when NULLs appeared**:

```sql
SELECT MIN(date_col), MAX(date_col), COUNT(*) FROM table WHERE column IS NULL;
```

### Fix Patterns

| Cause | Fix |
|---|---|
| Source data issue | Fix at source, or add COALESCE default |
| LEFT JOIN failure | Fix join condition, or make join required |
| COALESCE exhausted | Add additional fallback source |
| Conditional population | Document as expected, add `where:` to test |

---

## accepted_values

### What It Validates

Column values are within an allowed set.

```yaml
- accepted_values:
    arguments:
      values: ['active', 'inactive', 'pending']
```

### Common Failure Causes

1. **New valid value**: Business added a new status/type
2. **Data corruption**: Invalid value entered in source
3. **Case sensitivity**: 'Active' vs 'active'
4. **Upstream transformation**: Logic produces unexpected value

### Investigation Steps

1. **Find invalid values**:

```sql
SELECT column, COUNT(*) as cnt
FROM table_name
WHERE column NOT IN ('val1', 'val2', 'val3')
GROUP BY 1 ORDER BY cnt DESC;
```

2. **Check when invalid values appeared**:

```sql
SELECT column, MIN(date_col) as first_seen, MAX(date_col) as last_seen, COUNT(*)
FROM table_name
WHERE column NOT IN ('val1', 'val2', 'val3')
GROUP BY 1;
```

3. **Trace transformation logic**: Read the model SQL to see how the column
   is computed (CASE statements, mappings, etc.)

### Fix Patterns

| Cause | Fix |
|---|---|
| New valid value | Add to accepted_values list |
| Data corruption | Fix at source, or filter in model |
| Case sensitivity | Standardize case in model (UPPER/LOWER) |
| Transformation bug | Fix CASE statement or mapping logic |

---

## compare_model_counts

### What It Validates

Row counts between two models match (or meet a threshold).

### Common Failure Causes

1. **Filter difference**: One model has a WHERE clause the other doesn't
2. **Join difference**: One model joins to a table that filters rows
3. **Deduplication difference**: One model deduplicates, other doesn't
4. **Timing difference**: Models built at different times with changing data

### Investigation Steps

1. **Compare row counts**:

```sql
SELECT 'model_a' as model, COUNT(*) FROM model_a
UNION ALL
SELECT 'model_b' as model, COUNT(*) FROM model_b;
```

2. **Find rows in A but not B**:

```sql
SELECT a.key FROM model_a a
LEFT JOIN model_b b ON a.key = b.key
WHERE b.key IS NULL
LIMIT 20;
```

3. **Find rows in B but not A**:

```sql
SELECT b.key FROM model_b b
LEFT JOIN model_a a ON b.key = a.key
WHERE a.key IS NULL
LIMIT 20;
```

4. **Compare filters**: Read both model SQL files and compare WHERE clauses.

### Fix Patterns

| Cause | Fix |
|---|---|
| Filter difference | Align WHERE clauses |
| Join difference | Ensure consistent join logic |
| Deduplication difference | Apply same deduplication |
| Timing difference | Consider if test is appropriate |

---

## not_empty_string

### What It Validates

String column has no empty strings ('').

```yaml
- dbt_utils.not_empty_string
```

### Common Failure Causes

1. **Source sends empty strings**: Source system uses '' instead of NULL
2. **Default value**: Code defaults to '' when no value available
3. **Trim result**: TRIM() on whitespace-only string produces ''

### Investigation Steps

1. **Count empty strings**:

```sql
SELECT COUNT(*) FROM table WHERE column = '';
```

2. **Check source**:

```sql
SELECT COUNT(*) FROM source_table WHERE column = '';
```

3. **Check transformation**: Look for COALESCE(x, ''), NVL, IFNULL patterns.

### Fix Patterns

| Cause | Fix |
|---|---|
| Source sends '' | Convert '' to NULL in bronze: NULLIF(col, '') |
| Default value | Use NULL instead of '' as default |
| Trim result | Use NULLIF(TRIM(col), '') |
