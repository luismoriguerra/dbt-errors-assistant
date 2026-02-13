# Project-Specific Knowledge

This document contains knowledge specific to the LF dbt project that an agent
needs to understand to effectively debug test failures.

## Schema Structure

### Snowflake Schemas

| Layer | Schema Pattern | Example |
|---|---|---|
| Bronze | `analytics.bronze_<source>` | `analytics.bronze_fivetran_salesforce` |
| Silver Dim | `analytics.silver_dim` | `analytics.silver_dim` |
| Silver Fact | `analytics.silver_fact` | `analytics.silver_fact` |
| Gold | `analytics.gold_<domain>` | `analytics.gold_organization_dashboard` |
| Platinum | `analytics.platinum_<domain>` | `analytics.platinum_organization_dashboard` |

### Domain Suffixes

| Domain | Description |
|---|---|
| `organization_dashboard` | Organization-level metrics and dashboards |
| `individual_dashboard` | Individual contributor metrics |
| `lfx_one` | Cross-foundation unified metrics |
| `membership` | Membership and subscription data |
| `fact` | Generic fact tables (legacy naming) |

## File Paths

### Model SQL Files

```
submodules/lf-dbt/models/
├── bronze/
│   ├── <source>/           # e.g., fivetran_salesforce/
│   │   └── *.sql
├── silver/
│   ├── dim/
│   │   ├── <domain>/       # e.g., PCC_mapping_models/
│   │   │   └── *.sql
│   │   └── *.sql
│   ├── fact/
│   │   └── *.sql
│   └── helper_models/
│       └── *.sql
├── gold/
│   ├── <domain>/           # e.g., organization_dashboard/
│   │   └── *.sql
│   └── fact/
│       └── *.sql
└── platinum/
    └── <domain>/
        └── *.sql
```

### Test YAML Files

```
submodules/lf-dbt/models/
├── silver/
│   ├── dim/
│   │   └── *_tests.yml     # e.g., silver_dim_tests.yml
│   ├── fact/
│   │   └── *_tests.yml     # e.g., silver_fact_tests.yml
├── gold/
│   ├── <domain>/
│   │   └── *_tests.yml
└── platinum/
    └── <domain>/
        └── *_tests.yml
```

### Log Parser Tool

```
submodules/lf-dbt/tools/dbt-log-parser/
├── dbt_log_parser.py       # Main parser script
└── README.md
```

## Key Mapping Tables

### Account Mapping Chain

The project has a complex account mapping hierarchy for linking activities to
Salesforce accounts:

```
CrowdDev Organization
        │
        ▼
_silver_dim_cdev_org_to_account_id    (org_id → account_id, account_name)
        │
        ▼
_silver_dim_account_id_mapping        (base_account_id → mapped_account_id)
        │                             (base_account_name → mapped_account_name)
        │
        ▼
Final account_id, account_name
```

**Important models**:

| Model | Purpose | Key Columns |
|---|---|---|
| `_silver_dim_cdev_org_to_account_id` | Links CrowdDev orgs to Salesforce accounts | `org_id`, `account_id`, `account_name` |
| `_silver_dim_account_id_mapping` | Handles parent/child account mappings | `base_account_id`, `mapped_account_id`, `base_account_name`, `mapped_account_name` |

**Paths**:

```
models/silver/dim/PCC_mapping_models/_2_cdev_org_to_sf_account/_silver_dim_cdev_org_to_account_id.sql
models/silver/dim/PCC_mapping_models/_4_sf_account_to_parent_account/_silver_dim_account_id_mapping.sql
```

### Project Mapping

```
CrowdDev Segment
        │
        ▼
_silver_dim_active_segments           (project_slug → segment_id)
        │
        ▼
silver_dim_projects                   (project_slug → project metadata)
```

**Important models**:

| Model | Purpose |
|---|---|
| `_silver_dim_active_segments` | Maps project slugs to segment IDs |
| `silver_dim_projects` | Master project dimension with metadata |

## Common COALESCE Patterns

### Account Name Resolution

In fact tables, account names are typically resolved with a COALESCE chain:

```sql
COALESCE(
    account_mapping.mapped_account_name,     -- First: explicit mapping
    org_to_account.mapped_account_name,      -- Second: org-based lookup
    'Unknown'                                 -- Fallback
) AS account_name
```

**Debugging implication**: When `relationships` tests fail on `account_name`,
check ALL sources in the COALESCE chain, not just the primary.

### Project Resolution

```sql
COALESCE(
    project.project_slug,
    segment.project_slug,
    activity.project_slug
) AS project_slug
```

## Incremental Filter Patterns

### Multi-Source Incremental

Most silver fact models use multi-source incremental filters:

```sql
{% if is_incremental() %}
WHERE (
    source_a.ingestion_timestamp >= mv.max_source_a
    OR source_b.ingestion_timestamp >= mv.max_source_b
    OR source_c.ingestion_timestamp >= mv.max_source_c
)
{% endif %}
```

**Key insight**: If ANY source has a new timestamp, the row is re-processed.
But if ONLY a dimension changes (not a source), old rows are NOT updated.

### Ingestion Timestamp Columns

Common naming patterns:

| Column | Source |
|---|---|
| `*_ingestion_timestamp` | ETL ingestion time |
| `_fivetran_synced` | Fivetran sync timestamp |
| `updated_at` | Source system update time |
| `created_at` | Source system creation time |

## Key Fact Tables

| Table | Primary Grain | Key Columns |
|---|---|---|
| `silver_fact_crowd_dev_activities` | activity_id | `activity_id`, `member_id`, `project_id`, `account_id`, `timestamp` |
| `silver_fact_event_registrations` | registration_id | `registration_id`, `member_id`, `event_id`, `timestamp` |
| `silver_fact_training_completions` | completion_id | `completion_id`, `member_id`, `course_id`, `completion_date` |

## Key Dimension Tables

| Table | Primary Key | Key Attributes |
|---|---|---|
| `silver_dim_users` | user_id | `email`, `name`, `created_at` |
| `silver_dim_projects` | project_slug | `project_name`, `foundation`, `segment_ids` |
| `silver_dim_accounts` | account_id | `account_name`, `account_type`, `parent_account_id` |

## Data Sources

### Primary Sources

| Source | Schema Prefix | Description |
|---|---|---|
| `fivetran_salesforce` | `bronze_fivetran_salesforce` | Salesforce CRM data |
| `crowd_dev` | `bronze_kafka_crowd_dev` | Developer activity events |
| `training_insights` | `bronze_census_ti` | Training platform data |
| `event_management` | `bronze_fivetran_em` | Event registrations |

### Source Freshness

Typical refresh schedules:

- Fivetran: Every 6 hours
- Kafka: Near real-time (minutes)
- Census: Daily
