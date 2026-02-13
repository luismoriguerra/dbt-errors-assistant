# Medallion Architecture

The data warehouse follows a medallion architecture with four layers.
Understanding each layer's purpose helps diagnose where problems originate.

## Layer Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         DATA FLOW                                   │
│                                                                     │
│   Sources    ──►    Bronze    ──►    Silver    ──►    Gold/Platinum│
│   (raw)           (ingestion)      (business)       (reporting)    │
│                                                                     │
│   Fivetran        Minimal         Joins,           Aggregations,   │
│   Kafka           transforms,     transformations, time windows,   │
│   S3              type casting    business objects pre-computed    │
└─────────────────────────────────────────────────────────────────────┘
```

## Bronze Layer

**Purpose**: Raw data ingestion with minimal transformation.

**Characteristics**:

- 1:1 with source data
- Column renaming and type casting
- Filtering soft deletes and test data
- No business logic
- No joins to other tables

**Schema pattern**: `analytics.bronze_<source>.<table>`

**Examples**:

```
bronze_fivetran_salesforce.accounts
bronze_kafka_crowd_dev.activity_relations
bronze_census_ti.purchases
```

**Common failure causes**:

| Symptom | Cause |
|---|---|
| `not_null` failures | Source system delivering incomplete data |
| `accepted_values` failures | Source system added new enum values |
| `unique` failures | Source system has duplicate records |

**Debugging approach**:

- Check source system data quality
- Contact data provider if issues persist
- Consider adding COALESCE/defaults for optional fields

## Silver Layer

**Purpose**: Business logic, joins, and foundational data objects.

**Characteristics**:

- Joins multiple bronze sources
- Applies business logic and transformations
- Creates reusable dimension (dim) and fact tables
- Single source of truth for business entities

**Schema patterns**:

```
analytics.silver_dim.<table>    # Dimensions (users, projects, accounts)
analytics.silver_fact.<table>   # Facts (activities, events, transactions)
```

**Subdivisions**:

| Type | Purpose | Examples |
|---|---|---|
| `dim` | Dimension tables (entities) | `silver_dim_users`, `silver_dim_projects` |
| `fact` | Fact tables (events/transactions) | `silver_fact_activities`, `silver_fact_events` |
| `helper_models` | Reusable CTEs, prefixed with `_` | `_silver_dim_account_mapping` |

**Common failure causes**:

| Symptom | Cause |
|---|---|
| `not_null` from bronze | NULL propagation from source |
| `not_null` from join | LEFT JOIN key mismatch |
| `relationships` | FK references value not in dimension |
| `unique` | JOIN fan-out or missing deduplication |

**Debugging approach**:

- Trace column back to bronze sources
- Check JOIN conditions for compound keys
- Verify dimension tables are complete

## Gold Layer

**Purpose**: Aggregated metrics for specific business use cases.

**Characteristics**:

- Purpose-built for specific consumers
- Aggregations (SUM, COUNT, AVG)
- Denormalized for query efficiency
- Single query without additional joins

**Schema pattern**: `analytics.gold_<domain>.<table>`

**Examples**:

```
gold_organization_dashboard.member_contributions
gold_fact.code_contributions
gold_reporting.membership_onboarding
```

**Common failure causes**:

| Symptom | Cause |
|---|---|
| `unique` | GROUP BY missing columns, grain mismatch |
| `not_null` | Aggregation over NULL values |
| Cascading from silver | Upstream silver model has issues |

**Debugging approach**:

- Check GROUP BY includes all grain columns
- Verify upstream silver models pass tests
- Ensure aggregation handles NULLs correctly

## Platinum Layer

**Purpose**: Pre-computed reports with time windows.

**Characteristics**:

- Purpose-built for specific dashboards
- Pre-computed time ranges (last 7 days, YTD, etc.)
- Often UNION of multiple time periods
- Optimized for dashboard query patterns

**Schema pattern**: `analytics.platinum_<domain>.<table>`

**Examples**:

```
platinum_organization_dashboard.ecosystem_influence
platinum_individual_dashboard.yearly_contributions
platinum_lfx_one.foundation_health_metrics
```

**Common failure causes**:

| Symptom | Cause |
|---|---|
| `unique` | Time range overlap producing duplicates |
| `unique` | Missing time_range_type in composite key |
| Cascading from gold | Upstream gold model has issues |

**Debugging approach**:

- Verify time range logic doesn't overlap
- Check composite key includes all dimensions + time_range_type
- Verify upstream gold models pass tests

## Error Propagation

Errors typically cascade downstream:

```
Bronze failure
    │
    ├──► Silver dim failure (if dim uses bronze)
    │        │
    │        └──► Silver fact failure (if fact joins dim)
    │                 │
    │                 └──► Gold failure
    │                          │
    │                          └──► Platinum failure
    │
    └──► Silver fact failure (if fact uses bronze directly)
             │
             └──► Gold failure
                      │
                      └──► Platinum failure
```

**Investigation strategy**:

1. Start with the lowest layer that has failures
2. Fix bronze issues first (they cascade everywhere)
3. Work up through silver -> gold -> platinum
4. Re-run downstream tests after fixing upstream

## Layer-Specific Query Patterns

### Bronze Investigation

```sql
-- Check source data completeness
SELECT COUNT(*) as total, COUNT(column) as non_null, COUNT(*) - COUNT(column) as nulls
FROM analytics.bronze_<source>.<table>;
```

### Silver Investigation

```sql
-- Check JOIN success rate
SELECT
    COUNT(*) as total_rows,
    COUNT(b.key) as matched_rows,
    COUNT(*) - COUNT(b.key) as unmatched_rows
FROM analytics.silver_fact.<table> a
LEFT JOIN analytics.silver_dim.<table> b ON a.key = b.key;
```

### Gold/Platinum Investigation

```sql
-- Check for duplicate keys
SELECT key_col, time_range_type, COUNT(*) as cnt
FROM analytics.gold_<domain>.<table>
GROUP BY 1, 2 HAVING cnt > 1;
```
