# Query Patterns

Common SQL patterns the agent should use and anti-patterns to avoid.

## General Rules

1. **Always use `ANALYTICS` database** - No dev prefixes
2. **Fully qualify tables** - `ANALYTICS.<schema>.<table>`
3. **Always use LIMIT** - Default to `LIMIT 100` unless aggregating
4. **Prefer higher layers** - Platinum > Gold > Silver > Bronze
5. **Use `time_range_name`** - Don't recompute date ranges manually
6. **Use `aggregation_type`** - Filter for `single account` or `account group`

## Pattern: Organization Metrics

```sql
-- Top organizations by code contributions (current year)
SELECT
    account_id,
    account_name,
    contribution_count,
    commit_count,
    pull_request_count,
    contributors_count,
    maintainers_count
FROM ANALYTICS.gold_organization_dashboard.CODE_CONTRIBUTIONS
WHERE time_range_name = 'current_year'
    AND aggregation_type = 'single account'
ORDER BY contribution_count DESC
LIMIT 20
```

## Pattern: Member Contributions for an Org

```sql
-- Top contributors for a specific organization
SELECT
    member_display_name,
    contribution_count,
    commit_count,
    highest_type,
    last_activity_ts
FROM ANALYTICS.platinum_organization_dashboard.MEMBER_CONTRIBUTIONS
WHERE account_id = '<account_id>'
    AND time_range_name = 'current_year'
ORDER BY contribution_count DESC
LIMIT 50
```

## Pattern: Event Registrations by Foundation

```sql
-- Event registrations for an organization across a foundation
SELECT
    event_name,
    event_start_date,
    COUNT(*) AS registration_count
FROM ANALYTICS.gold_organization_dashboard.EVENT_REGISTRATIONS
WHERE account_id = '<account_id>'
    AND foundation_id = '<foundation_id>'
GROUP BY 1, 2
ORDER BY event_start_date DESC
LIMIT 50
```

## Pattern: Membership Status

```sql
-- Current active memberships for an organization
SELECT
    project_name,
    membership_tier,
    membership_status,
    membership_price,
    start_date,
    end_date,
    churn_risk
FROM ANALYTICS.silver_dim.CURRENT_ACCOUNT_PROJECT_MEMBERSHIP
WHERE account_id = '<account_id>'
    AND is_currently_active = TRUE
ORDER BY project_name
```

## Pattern: Ecosystem Influence Leaderboard

```sql
-- Top organizations by ecosystem influence for a project
SELECT
    account_id,
    account_name,
    influence_score
FROM ANALYTICS.platinum_organization_dashboard.ECOSYSTEM_INFLUENCE_LEADERBOARD
WHERE project_id = '<project_id>'
    AND time_range_name = 'current_year'
ORDER BY influence_score DESC
LIMIT 20
```

## Pattern: Project Lookup

```sql
-- Find a project by name
SELECT
    project_id,
    project_name,
    project_slug,
    foundation_id,
    foundation_name,
    project_type
FROM ANALYTICS.gold_organization_dashboard.PROJECTS
WHERE LOWER(project_name) LIKE '%kubernetes%'
```

## Pattern: Meeting Attendance

```sql
-- Board meeting attendance for a project
SELECT
    account_name,
    meeting_invitations_current_year,
    meeting_attendance_current_year,
    attendance_percentage_current_year
FROM ANALYTICS.platinum_organization_dashboard.BOARD_MEETINGS
WHERE project_id = '<project_id>'
ORDER BY attendance_percentage_current_year DESC
```

## Pattern: Monthly Trends

```sql
-- Monthly contribution trend for an org
SELECT
    year,
    month,
    span_date,
    contribution_count,
    commit_count,
    pr_merged_count
FROM ANALYTICS.platinum_organization_dashboard.MEMBER_CONTRIBUTIONS_BY_MONTH
WHERE account_id = '<account_id>'
    AND time_range_name = 'current_year'
ORDER BY span_date
```

## Pattern: Geographic Distribution

```sql
-- Members by country for an org
SELECT
    country,
    member_count
FROM ANALYTICS.platinum_organization_dashboard.MEMBERS_BY_REGION
WHERE account_id = '<account_id>'
    AND time_range_name = 'current_year'
    AND is_all_projects = TRUE
ORDER BY member_count DESC
LIMIT 20
```

## Pattern: Survey NPS

```sql
-- NPS by project
SELECT
    project_name,
    survey_title,
    COUNT(CASE WHEN nps_category = 'Promoter' THEN 1 END) AS promoters,
    COUNT(CASE WHEN nps_category = 'Detractor' THEN 1 END) AS detractors,
    COUNT(*) AS total_responses,
    ROUND(
        (COUNT(CASE WHEN nps_category = 'Promoter' THEN 1 END)
         - COUNT(CASE WHEN nps_category = 'Detractor' THEN 1 END))
        * 100.0 / NULLIF(COUNT(*), 0), 1
    ) AS nps_score
FROM ANALYTICS.gold_reporting.SURVEY_RESPONSES
WHERE project_name IS NOT NULL
GROUP BY 1, 2
ORDER BY nps_score DESC
```

---

## Anti-Patterns (Avoid)

### Never search all schemas to find a table

The routing logic already tells you which production schema to use. Do not
use `snowflake_list_schemas` to scan all schemas looking for a table.

```
-- BAD: listing all schemas to find where MAINTAINERS lives
snowflake_list_schemas()  →  finds LF_LUIS_gold_organization_dashboard, DEV_CGABLER_gold_organization_dashboard, gold_organization_dashboard
                          →  queries LF_LUIS_ first (WRONG)

-- GOOD: go directly to the production schema
SELECT ... FROM ANALYTICS.gold_organization_dashboard.MAINTAINERS ...
```

### Never query a developer schema to verify data exists

Even to "check if data is there," developer schemas are off-limits. Always
inspect data in production schemas only.

```sql
-- BAD: checking a developer schema for data
SELECT COUNT(*) FROM ANALYTICS.LF_LUIS_gold_organization_dashboard.MAINTAINERS

-- BAD: comparing data across dev and prod schemas
SELECT COUNT(*) FROM ANALYTICS.DEV_CGABLER_gold_organization_dashboard.MAINTAINERS

-- GOOD: only query production
SELECT COUNT(*) FROM ANALYTICS.gold_organization_dashboard.MAINTAINERS
```

### Never use developer schema prefixes

Developer schemas like `LF_LUIS_`, `DEV_`, `STG_`, `TEST_`, `PR_`, `CI_`
are personal or CI/CD schemas. Generated SQL must always use the production
schema names directly.

```sql
-- BAD: developer schema prefix
SELECT account_name
FROM ANALYTICS.LF_LUIS_platinum_organization_dashboard.MEMBER_CONTRIBUTIONS
WHERE time_range_name = 'current_year'

-- BAD: dev environment prefix
SELECT account_name
FROM ANALYTICS.DEV_gold_organization_dashboard.CODE_CONTRIBUTIONS
WHERE time_range_name = 'current_year'

-- GOOD: production schema only
SELECT account_name
FROM ANALYTICS.platinum_organization_dashboard.MEMBER_CONTRIBUTIONS
WHERE time_range_name = 'current_year'
```

**Detection rule**: If any schema name in your query contains `lf_`, `dev_`,
`stg_`, `test_`, `pr_`, or `ci_` before the actual schema name, strip the
prefix and use only the base schema.

### Never compute date ranges manually when `time_range_name` exists

```sql
-- BAD: manual date filtering on a platinum table
WHERE activity_date >= '2024-01-01' AND activity_date < '2025-01-01'

-- GOOD: use the pre-computed time range
WHERE time_range_name = '2024'
```

### Never join platinum tables to each other

Platinum tables are already fully denormalized. Joining them produces
cartesian explosions.

```sql
-- BAD: joining two platinum tables
SELECT * FROM platinum_organization_dashboard.MEMBER_CONTRIBUTIONS mc
JOIN platinum_organization_dashboard.ALL_EVENTS_WITH_ATTENDEES ea
  ON mc.account_id = ea.account_id

-- GOOD: query each separately
```

### Never use SELECT *

Always list specific columns. Many tables have 30+ columns and returning
all of them wastes bandwidth and makes results hard to read.

```sql
-- BAD
SELECT * FROM ANALYTICS.silver_dim.MEMBERSHIPS

-- GOOD
SELECT account_id, project_name, membership_tier, membership_status
FROM ANALYTICS.silver_dim.MEMBERSHIPS
WHERE is_currently_active = TRUE
```

### Never query bronze when silver/gold has the answer

Bronze tables are raw and unnormalized. They require joining and
filtering that the higher layers already handle.

### Always include LIMIT

Even for aggregations, include a reasonable LIMIT to prevent runaway queries.

### Avoid querying helper tables (prefixed with `_`)

Tables like `_B2B_PARENT_MAPPING`, `_CROWD_DEV_SEGMENTS_UNION` are
intermediate models. Use the final published tables instead.

---

## Finding the Right Account/Project ID

When the user provides a name, always look it up first:

```sql
-- Find account by name
SELECT DISTINCT account_id, account_name
FROM ANALYTICS.platinum_organization_dashboard.MEMBER_CONTRIBUTIONS
WHERE LOWER(account_name) LIKE '%google%'
LIMIT 10

-- Find project by name
SELECT project_id, project_name, foundation_name
FROM ANALYTICS.gold_organization_dashboard.PROJECTS
WHERE LOWER(project_name) LIKE '%cncf%'
LIMIT 10
```
