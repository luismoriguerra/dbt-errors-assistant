# Architecture: Medallion Data Warehouse

## Database

All queries target a single database:

```
ANALYTICS
```

Tables are referenced as `ANALYTICS.<schema>.<table>`.
Never include developer prefixes (`LF_LUIS_`, `DEV_*`, etc.).

## Medallion Layers

The warehouse follows a four-layer medallion architecture. Each layer has a
clear purpose and the agent should pick the **highest layer** that answers the
question (prefer platinum > gold > silver > bronze).

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   BRONZE    │────▶│   SILVER    │────▶│    GOLD     │────▶│  PLATINUM   │
│  Raw data   │     │  Business   │     │  Aggregated │     │ Pre-computed │
│  1:1 source │     │  objects    │     │  metrics    │     │ time-window │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
```

### Bronze (Raw)

- 1:1 mapping with source systems
- Minimal transformations: column rename, type cast, delete filtering
- No business logic
- Materialized as **views**

### Silver (Business Objects)

- Joins, business logic, reusable entities
- Split into **dim** (dimensions) and **fact** (facts)
- Core objects: users, organizations, projects, memberships, activities
- Materialized as **tables**

### Gold (Aggregated Metrics)

- Purpose-built metrics for specific dashboards/use cases
- Organization Dashboard, Individual Dashboard, Reporting, Sales
- Materialized as **tables**

### Platinum (Pre-computed Reports)

- Time-windowed aggregations (current year, last year, all-time)
- Dashboard-ready: clients query directly without joins or time filters
- Largest tables in the warehouse (some 100M+ rows)
- Materialized as **tables**

### Semantic (dbt Semantic Layer)

- Metric definitions for BI tools
- Not directly queried; consumed via dbt Semantic Layer API
- Materialized as **tables**

## Layer Selection Guide

| Question Type | Preferred Layer | Why |
|---------------|-----------------|-----|
| "Show me dashboard metrics for org X" | Platinum | Pre-aggregated, time-windowed |
| "How many event registrations by org?" | Gold | Aggregated per use case |
| "Who are the members of project Y?" | Silver | Business entities |
| "What raw data came from Salesforce?" | Bronze | Source-level data |

## Schema Naming Convention

Schemas follow a strict `<layer>_<domain>` pattern:

```
bronze_fivetran_salesforce
silver_dim
gold_organization_dashboard
platinum_lfx_one
```

See [Schema Catalog](./schema-catalog.md) for the complete list.

## Table Naming Convention

Within each schema, table names are short and descriptive:

- Schema encodes the layer + domain
- Table name is just the entity: `USERS`, `MEMBERSHIPS`, `CDP_ACTIVITIES`
- Helper/intermediate tables start with `_` prefix (e.g., `_B2B_PARENT_MAPPING`)
- The agent should avoid querying `_` prefixed tables unless specifically needed

## Key Identifiers

These identifiers appear across multiple tables and are the primary join keys:

| Identifier | Description | Found In |
|------------|-------------|----------|
| `account_id` | LFX organization/account ID | silver, gold, platinum |
| `project_id` | LFX project ID | all layers |
| `foundation_id` | Parent foundation ID | gold, platinum |
| `user_id` / `lfx_user_id` | LFX user identifier | silver, gold |
| `member_id` | Community dev member ID | silver, gold, platinum |
| `segment_id` | Project segment/sub-project ID | silver |
| `organization_id` | CrowdDev organization ID | silver |
| `event_id` | Event identifier | silver, gold, platinum |
| `asset_id` | Membership asset ID (Salesforce) | silver |

## Time Range Patterns

Platinum models include a `time_range_name` column with standard values:

| Value | Meaning |
|-------|---------|
| `current_year` | Calendar year to date |
| `last_year` | Previous full calendar year |
| `prev_year` | Two years ago |
| `alltime` | All historical data |
| `2024`, `2023`, etc. | Specific year |

Filter by `time_range_name` instead of computing date ranges manually.

## Aggregation Types

Organization dashboard models include an `aggregation_type` column:

| Value | Meaning |
|-------|---------|
| `single account` | Metrics for one organization |
| `account group` | Metrics rolled up to conglomerate/parent |
