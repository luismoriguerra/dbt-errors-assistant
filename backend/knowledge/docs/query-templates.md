# Snowflake Query Templates

Reusable SQL query templates for diagnosing dbt test failures.
Replace placeholders (`<table>`, `<column>`, etc.) with actual values.

## Relationships Test Queries

### Count Missing FK Values

```sql
-- How many rows have FK values not in parent?
SELECT COUNT(*) as failing_rows
FROM <child_table> child
WHERE child.<fk_column> IS NOT NULL
  AND child.<fk_column> NOT IN (
    SELECT parent.<pk_column>
    FROM <parent_table> parent
    WHERE parent.<pk_column> IS NOT NULL
  );
```

### List Missing FK Values with Counts

```sql
-- What values are missing and how many rows each?
SELECT
    child.<fk_column> as missing_value,
    COUNT(*) as row_count
FROM <child_table> child
WHERE child.<fk_column> NOT IN (
    SELECT parent.<pk_column>
    FROM <parent_table> parent
    WHERE parent.<pk_column> IS NOT NULL
)
AND child.<fk_column> IS NOT NULL
GROUP BY 1
ORDER BY 2 DESC
LIMIT 20;
```

### Check if Values Exist with Different Name

```sql
-- Do these values exist under a different name? (for ID-based FKs)
SELECT
    parent.<id_column> as id,
    parent.<name_column> as current_name
FROM <parent_table> parent
WHERE parent.<id_column> IN (
    SELECT child.<fk_id_column>
    FROM <child_table> child
    WHERE child.<fk_name_column> NOT IN (
        SELECT p.<name_column> FROM <parent_table> p
    )
)
LIMIT 20;
```

### Analyze Stale Incremental Data

```sql
-- When were the failing rows last updated?
SELECT
    child.<fk_column> as failing_value,
    MIN(child.<timestamp_column>) as first_seen,
    MAX(child.<timestamp_column>) as last_seen,
    COUNT(*) as row_count
FROM <child_table> child
WHERE child.<fk_column> NOT IN (
    SELECT parent.<pk_column> FROM <parent_table> parent
)
GROUP BY 1
ORDER BY 3 DESC
LIMIT 20;
```

---

## Unique Test Queries

### Find Duplicate Keys

```sql
-- Which keys are duplicated and how many times?
SELECT
    <key_column>,
    COUNT(*) as duplicate_count
FROM <table>
GROUP BY 1
HAVING COUNT(*) > 1
ORDER BY 2 DESC
LIMIT 20;
```

### Inspect Specific Duplicate

```sql
-- Show all rows for a specific duplicate key
SELECT *
FROM <table>
WHERE <key_column> = '<duplicate_value>'
ORDER BY <timestamp_column> DESC;
```

### Check for JOIN Fan-Out

```sql
-- Compare row counts before and after JOIN
SELECT 'before_join' as stage, COUNT(*) as row_count
FROM <left_table>

UNION ALL

SELECT 'after_join' as stage, COUNT(*)
FROM <left_table> a
LEFT JOIN <right_table> b ON a.<join_key> = b.<join_key>;
```

### Find Fan-Out Source

```sql
-- Which joined keys produce multiple matches?
SELECT
    b.<join_key>,
    COUNT(*) as matches_per_key
FROM <right_table> b
GROUP BY 1
HAVING COUNT(*) > 1
ORDER BY 2 DESC
LIMIT 20;
```

---

## Not Null Test Queries

### Count NULLs

```sql
-- How many NULLs exist?
SELECT
    COUNT(*) as total_rows,
    COUNT(<column>) as non_null_rows,
    COUNT(*) - COUNT(<column>) as null_rows,
    ROUND(100.0 * (COUNT(*) - COUNT(<column>)) / COUNT(*), 2) as null_percentage
FROM <table>;
```

### Determine NULL Source (JOIN Check)

```sql
-- Are NULLs from JOIN failures or source data?
SELECT
    CASE
        WHEN joined.<key> IS NULL THEN 'join_failed'
        WHEN source.<column> IS NULL THEN 'source_null'
        ELSE 'other'
    END as null_cause,
    COUNT(*) as row_count
FROM <main_table> main
LEFT JOIN <joined_table> joined ON main.<join_key> = joined.<key>
LEFT JOIN <source_table> source ON main.<source_key> = source.<key>
WHERE main.<column> IS NULL
GROUP BY 1;
```

### When Did NULLs Appear?

```sql
-- Timeline of NULL values
SELECT
    DATE_TRUNC('day', <timestamp_column>) as date,
    COUNT(*) as null_count
FROM <table>
WHERE <column> IS NULL
GROUP BY 1
ORDER BY 1 DESC
LIMIT 30;
```

---

## Accepted Values Test Queries

### Find Invalid Values

```sql
-- What values exist outside the accepted list?
SELECT
    <column> as invalid_value,
    COUNT(*) as row_count
FROM <table>
WHERE <column> NOT IN (<'value1'>, <'value2'>, <'value3'>)
GROUP BY 1
ORDER BY 2 DESC;
```

### Track When Invalid Values Appeared

```sql
-- When did each invalid value first appear?
SELECT
    <column> as invalid_value,
    MIN(<timestamp_column>) as first_seen,
    MAX(<timestamp_column>) as last_seen,
    COUNT(*) as total_rows
FROM <table>
WHERE <column> NOT IN (<'value1'>, <'value2'>, <'value3'>)
GROUP BY 1
ORDER BY 2 DESC;
```

---

## Compare Model Counts Queries

### Simple Row Count Comparison

```sql
-- Compare row counts between two models
SELECT 'model_a' as model, COUNT(*) as row_count FROM <model_a>
UNION ALL
SELECT 'model_b' as model, COUNT(*) FROM <model_b>;
```

### Find Rows in A Not in B

```sql
-- What keys exist in A but not in B?
SELECT a.<key_column>
FROM <model_a> a
LEFT JOIN <model_b> b ON a.<key_column> = b.<key_column>
WHERE b.<key_column> IS NULL
LIMIT 20;
```

### Find Rows in B Not in A

```sql
-- What keys exist in B but not in A?
SELECT b.<key_column>
FROM <model_b> b
LEFT JOIN <model_a> a ON b.<key_column> = a.<key_column>
WHERE a.<key_column> IS NULL
LIMIT 20;
```

---

## Incremental Model Queries

### Check Incremental Timestamps

```sql
-- What's the max timestamp in the model?
SELECT
    MAX(<ingestion_timestamp>) as max_ingestion,
    MAX(<source_timestamp>) as max_source_timestamp,
    COUNT(*) as total_rows
FROM <model>;
```

### Find Stale Rows

```sql
-- Which rows haven't been updated recently?
SELECT
    DATE_TRUNC('month', <timestamp_column>) as month,
    COUNT(*) as row_count
FROM <model>
GROUP BY 1
ORDER BY 1 DESC
LIMIT 12;
```

### Compare Fact vs Dimension Timestamps

```sql
-- Are dimension updates newer than fact rows?
SELECT
    'fact_max' as source, MAX(fact.<timestamp>) as max_ts FROM <fact_table> fact
UNION ALL
SELECT
    'dim_max' as source, MAX(dim.<timestamp>) FROM <dim_table> dim;
```

---

## General Diagnostic Queries

### Table Statistics

```sql
-- Get basic table statistics
SELECT
    COUNT(*) as total_rows,
    COUNT(DISTINCT <key_column>) as unique_keys,
    MIN(<timestamp_column>) as min_timestamp,
    MAX(<timestamp_column>) as max_timestamp
FROM <table>;
```

### Column Value Distribution

```sql
-- Understand value distribution for a column
SELECT
    <column>,
    COUNT(*) as row_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) as percentage
FROM <table>
GROUP BY 1
ORDER BY 2 DESC
LIMIT 20;
```

### Sample Failing Rows

```sql
-- Get sample rows for manual inspection
SELECT *
FROM <table>
WHERE <condition>
LIMIT 5;
```

### Check for Empty Strings

```sql
-- Count empty strings vs NULLs
SELECT
    CASE
        WHEN <column> IS NULL THEN 'null'
        WHEN <column> = '' THEN 'empty_string'
        WHEN TRIM(<column>) = '' THEN 'whitespace_only'
        ELSE 'has_value'
    END as value_type,
    COUNT(*) as row_count
FROM <table>
GROUP BY 1;
```

---

## COALESCE Analysis Queries

### Identify COALESCE Source

```sql
-- Which source provided each row's value?
SELECT
    CASE
        WHEN source_a.<column> IS NOT NULL THEN 'source_a'
        WHEN source_b.<column> IS NOT NULL THEN 'source_b'
        WHEN source_c.<column> IS NOT NULL THEN 'source_c'
        ELSE 'all_null'
    END as value_source,
    COUNT(*) as row_count
FROM <main_table> main
LEFT JOIN <source_a> source_a ON main.<key> = source_a.<key>
LEFT JOIN <source_b> source_b ON main.<key> = source_b.<key>
LEFT JOIN <source_c> source_c ON main.<key> = source_c.<key>
GROUP BY 1;
```

### Find COALESCE Mismatches

```sql
-- Where do COALESCE sources disagree?
SELECT
    source_a.<column> as source_a_value,
    source_b.<column> as source_b_value,
    COUNT(*) as row_count
FROM <main_table> main
LEFT JOIN <source_a> source_a ON main.<key> = source_a.<key>
LEFT JOIN <source_b> source_b ON main.<key> = source_b.<key>
WHERE source_a.<column> IS NOT NULL
  AND source_b.<column> IS NOT NULL
  AND source_a.<column> != source_b.<column>
GROUP BY 1, 2
ORDER BY 3 DESC
LIMIT 20;
```
