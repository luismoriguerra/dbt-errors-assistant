# dbt Core Concepts

Essential dbt knowledge required for debugging test failures.

## Materializations

| Type | Description | When Updated | Key Consideration |
|---|---|---|---|
| `table` | Full table rebuild every run | Every run | Clean slate each time |
| `view` | SQL view, no data storage | Query time | Always reflects current upstream data |
| `incremental` | Appends/updates only changed rows | When filter matches | **Historical rows may be stale** |
| `ephemeral` | Inline CTE, not materialized | Query time | No physical table to query |

### Incremental Models

Incremental models are the most complex and most common source of debugging issues.

**How they work:**

```sql
{{
    config(
        materialized='incremental',
        unique_key=['_key']
    )
}}

SELECT ...
FROM source_table

{% if is_incremental() %}
WHERE updated_at >= (SELECT MAX(updated_at) FROM {{ this }})
{% endif %}
```

**Key behaviors:**

1. First run: Full table build (like `table` materialization)
2. Subsequent runs: Only process rows matching the incremental filter
3. `unique_key`: Determines which existing rows to UPDATE vs INSERT
4. Historical rows: **Never re-processed** unless their source timestamps change

**Common issues:**

- Dimension attribute changes (renames) don't propagate to historical fact rows
- NULLs in timestamp columns can cause rows to be skipped
- Multiple incremental filters (OR conditions) can be hard to reason about

## Test Types

### Built-in Tests

| Test | Validates | Failure Means |
|---|---|---|
| `not_null` | Column has no NULL values | NULLs exist where they shouldn't |
| `unique` | Column has no duplicate values | Duplicate keys exist |
| `accepted_values` | Column values are in allowed list | Unexpected values found |
| `relationships` | FK values exist in parent table | Orphaned references |

### dbt_utils Tests

| Test | Validates | Failure Means |
|---|---|---|
| `unique_combination_of_columns` | Composite key is unique | Duplicate composite keys |
| `not_empty_string` | String column has no empty strings | Empty strings where values expected |
| `relationships_where` | Conditional FK validation | Orphaned references (filtered) |

### Custom Tests

| Test | Validates | Failure Means |
|---|---|---|
| `compare_model_counts` | Row counts match between models | Data loss or duplication |
| `unmapped_*` | Mapping coverage | Values without mappings |
| `platinum_membership_*` | Business rules | Business logic violations |

## Test Configuration

```yaml
columns:
  - name: account_name
    data_tests:
      - relationships:
          arguments:
            to: ref('_silver_dim_account_id_mapping')
            field: base_account_name
          config:
            severity: warn  # warn instead of fail
            where: "account_name IS NOT NULL"  # filter test scope
```

**Key config options:**

- `severity`: `error` (default) or `warn`
- `where`: Filter rows before testing
- `limit`: Max rows to check (sampling)

## The ref() Function

```sql
FROM {{ ref('silver_dim_users') }}
```

**What it does:**

1. Creates a DAG dependency between models
2. Resolves to the correct schema/table name for the environment
3. Enables dbt to run models in the correct order

**For debugging:**

- `ref('model_name')` -> `analytics.<schema>.<model_name>` in prod
- The referenced model must exist and pass before the current model runs

## The source() Function

```sql
FROM {{ source('fivetran_salesforce', 'accounts') }}
```

**What it does:**

1. References a raw source table (not a dbt model)
2. Defined in `sources.yml` files
3. Can have freshness checks

**For debugging:**

- Source data issues often manifest as bronze layer failures
- Check `sources.yml` for the actual table name and schema

## Jinja Templating

### Common Patterns

```sql
-- Conditional logic
{% if is_incremental() %}
WHERE updated_at >= (SELECT MAX(updated_at) FROM {{ this }})
{% endif %}

-- Variable usage
WHERE project_slug = '{{ var("target_project") }}'

-- Macro calls
{{ dbt_utils.generate_surrogate_key(['col1', 'col2']) }}
```

### Debugging Jinja

The compiled SQL (with Jinja resolved) is in:

```
target/compiled/<project>/<path>/<model>.sql
```

For test SQL:

```
target/compiled/<project>/<path>/<test_name>.sql
```

## DAG and Dependencies

```
bronze_source -> silver_dim -> gold_report -> platinum_dashboard
                    |
                    v
              silver_fact
```

**Implications for debugging:**

- A failure in `silver_dim` will cascade to all downstream models
- Test failures in `silver_fact` may be caused by issues in `silver_dim`
- Always check upstream models when debugging downstream failures

## Model Configuration

```yaml
# In dbt_project.yml or model config block
models:
  project_name:
    silver:
      +materialized: incremental
      +schema: silver_fact
      +tags: ['silver', 'fact']
```

**Key configs for debugging:**

- `materialized`: How the model is built
- `schema`: Where the table lives in Snowflake
- `unique_key`: For incremental models, determines merge behavior
- `cluster_by`: Snowflake clustering keys (affects query performance)
