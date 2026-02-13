# Schema Catalog

All schemas live in the `ANALYTICS` database. Reference tables as
`ANALYTICS.<schema>.<table>`.

## Bronze Schemas (Raw Layer)

Source data with minimal transformations. Materialized as views.

| Schema | Source System | Key Tables |
|--------|--------------|------------|
| `bronze_fivetran_salesforce` | Salesforce B2C | ACCOUNT, PROJECT__C, MERGED_USER, ALTERNATE_EMAIL__C, PRODUCT2, MEETING__C, MEETING_ATTENDEES__C |
| `bronze_fivetran_salesforce_b2b` | Salesforce B2B | ACCOUNT, ASSET, PRODUCT2, OPPORTUNITY, CONTACT, MEMBERSHIP__C, USER, BUNDLE_PRODUCT__C |
| `bronze_fivetran_platform` | LFX Platform | EVENT_REGISTRATION, EVENT, EVENT_GOAL, USER_IDENTITIES, COMMITTEE_AUDIT_LOG, REPOSITORY, ORGANIZATION_USER, MEMBERSHIP, PRODUCT2 |
| `bronze_kafka_crowd_dev` | Kafka CDP | ACTIVITIES, MEMBERS, MEMBER_IDENTITIES, ORGANIZATIONS, ORGANIZATION_IDENTITIES, SEGMENTS, MAINTAINERS_INTERNAL, MENTIONS_SINK |
| `bronze_fivetran_crowd_dev` | Fivetran CDP | ACTIVITIES, MEMBERS, MEMBERIDENTITIES, ORGANIZATIONS, SEGMENTS |
| `bronze_census_ti` | Training Institute | COURSES, COURSE_GROUPS, PURCHASES, USERS, CERTIFICATES, SUBSCRIPTIONPURCHASES, BUNDLES |
| `bronze_fivetran_easycla` | EasyCLA | CLA_PROD_SIGNATURES, CLA_PROD_COMPANIES, CLA_PROD_PROJECTS, CLA_PROD_USERS |
| `bronze_fivetran_platform` | LFX Platform | EVENT_REGISTRATION, EVENT, USER_IDENTITIES, ORGANIZATION_USER, MEMBERSHIP |
| `bronze_fivetran_mentorship` | Mentorship | JOBSPRING_PROD_USERS, JOBSPRING_PROD_PROJECTS, JOBSPRING_PROD_PROGRAM_TERMS |
| `bronze_fivetran_auth0` | Auth0 | USERS |
| `bronze_snowflake_hubspot` | HubSpot | CONTACTS, COMPANIES, ENGAGEMENTS, CAMPAIGNS, MARKETING_EMAILS, BLOG_POSTS |
| `bronze_segment` | Segment | PAGES, USERS, IDENTIFIES, EVENT_REGISTERED |
| `bronze_fivetran_ads_platform` | Google/LinkedIn/Microsoft/Reddit Ads | Various ad performance and history tables |
| `bronze_stripe` | Stripe | BALANCE_TRANSACTIONS, CHARGES, CUSTOMERS, INVOICES, SUBSCRIPTIONS, PRICES |
| `bronze_bevy` | Bevy | CHAPTERS, CHAPTER_EVENTS, CHAPTER_MEMBERS, CHAPTER_EVENT_ATTENDEES |
| `bronze_airflow` | Airflow | BRANDWATCH_DATA, CISION_DATA |
| `bronze_sales_mql` | Sales MQL | SALES_MQL_DASHBOARD |
| `bronze_fivetran_dynamodb` | DynamoDB | ITX_ZOOM_PAST_MEETINGS, ITX_SURVEYS, ITX_SURVEY_RESPONSES, ITX_GROUPSIO_V_2_SUBGROUP |
| `bronze_fivetran_gsheets` | Google Sheets | PROJECT_HEALTH_EVENT_SPONSORSHIP_GOALS, TNC_GOALS, EVENTS_BACKFILL |
| `bronze_fivetran_cross_sell` | Cross-sell | PROMOTION, PROMOTION_CLAIM |
| `bronze_fivetran_couponator` | Couponator | COUPONS |
| `bronze_raw` | Raw/Repository | REPOSITORY_REPORTS |

## Silver Schemas (Business Objects Layer)

Reusable business entities. Materialized as tables.

### `silver_dim` (Dimensions)

Core business entities. The most frequently joined schema.

| Table | Rows (approx) | Description |
|-------|---------------|-------------|
| `ACCOUNT_ID_MAP` | 180M | Maps various IDs to LFX account IDs |
| `CDP_ACTIVITIES` | 3M | Unified community platform activities |
| `USERS` | varies | User dimension with name, email, country, photo |
| `EDX_USERS` | 567K | EdX platform users |
| `ORGANIZATIONS` | 659K | Organization master data with social profiles |
| `EDX_COURSE_ENROLLMENTS` | 722K | EdX course enrollment details |
| `MEMBERSHIPS` | 50K | Historical membership data (all years) |
| `CURRENT_ACCOUNT_PROJECT_MEMBERSHIP` | 8K | Current active memberships only |
| `PROJECT_SEGMENTS` | 6.6K | Projects with segment hierarchy |
| `PROJECT_SPINE` | 4.2K | Core project reference table |
| `INSIGHTS_PROJECTS` | 10K | CDP project definitions |
| `SUB_SEGMENTS` | 5.3K | Sub-project/repository segments |
| `ACTIVE_SEGMENTS` | 1.7K | Currently active project segments |
| `CDP_ACTIVITY_TYPES` | 89 | Activity type reference |
| `MAINTAINERS` | varies | Project maintainer data |
| `COMMITTEE` | varies | Committee and governance data |
| `OPPORTUNITY_LINE_ITEMS` | 62K | Enriched Salesforce opportunity data |
| `CONTRIBUTOR_CURRENT_EMPLOYER` | 19K | Contributor current employer mapping |
| `PROJECT_REPOSITORIES` | 7.4K | Project-to-repository mapping |
| `ACCOUNT_MEMBERSHIP` | 14K | Account membership summary |
| `EVENT_REGISTRATION_CUSTOM_FIELDS` | 452K | Custom field data for event registrations |

### `silver_fact` (Facts)

Transactional/event data at the grain level.

| Table | Description |
|-------|-------------|
| `CROWD_DEV_ACTIVITIES` | Raw community dev activities |
| `WEB_ACTIVITIES` | Web analytics activities |
| `TI_COURSE_PURCHASES` | Training Institute purchases |
| `EVENT_REGISTRATIONS` | Event registration records |
| `EVENT_SPEAKERS` | Event speaker records |
| `EVENT_SPONSORSHIPS` | Event sponsorship records |
| `SOCIAL_LISTENING_MENTIONS` | Social media mentions |
| `STRIPE_TRANSACTIONS` | Stripe payment transactions |
| `PAID_ADS` | Paid advertising data |

### `silver_organization_dashboard`

Pre-filtered data for org dashboard use cases.

### `silver_segment`

Segment (web analytics) specific models.

## Gold Schemas (Aggregated Metrics Layer)

Purpose-built for specific dashboards. Materialized as tables.

### `gold_organization_dashboard`

| Table | Rows (approx) | Description |
|-------|---------------|-------------|
| `PROJECT_MEMBERSHIPS` | 5.7M | All project memberships for all accounts |
| `TNC_ENROLLMENTS_BY_PROJECT` | 518K | TNC enrollments aggregated by project |
| `EVENT_REGISTRATIONS_BY_PROJECT` | 354K | Event registrations by project |
| `EVENT_REGISTRATIONS` | 352K | Event registrations by organization |
| `TNC_ENROLLMENTS` | 331K | TNC enrollments by organization |
| `ENROLLMENTS` | 142K | Course enrollments |
| `TNC_CERTIFICATES_BY_PROJECT` | 46K | TNC certificates by project |
| `COMMITTEE_MEMBERS` | 45K | Committee members by org |
| `ORG_CODE_CONTRIBUTIONS` | 38K | Code contributions by org |
| `EVENT_SPEAKERS_BY_PROJECT` | 27K | Event speakers by project |
| `EVENT_SPEAKERS` | 27K | Event speakers by org |
| `TNC_CERTIFICATES` | 24K | TNC certificates by org |
| `CODE_COMMITS` | 18K | Individual commits by org/project |
| `CERTIFICATES` | 14K | Certificates by org |
| `PULL_REQUESTS` | 7K | Pull requests by org/project |
| `PROJECTS` | 1.5K | Project reference with foundation mapping |
| `PRODUCT_KPI_COUNTS_BY_ORG` | 1.2K | KPI counts per org |

### `gold_fact`

| Table | Rows (approx) | Description |
|-------|---------------|-------------|
| `MEMBER_USER_MAPPING` | 599K | Maps member IDs to user IDs |
| `CERTIFICATES` | 463K | All TI certificates |
| `PROJECT_HEALTH_METRICS` | 130K | Health score and software value per project |
| `OPPORTUNITY_LINE_ITEMS` | 62K | Enriched sales data |
| `PROJECT_MAINTAINERS_OVER_TIME` | 14K | Maintainer tenure per project |
| `ENROLLMENTS` | 1.3K | Course enrollments |
| `CODE_CONTRIBUTIONS` | varies | Code contribution activities |

### `gold_reporting`

| Table | Description |
|-------|-------------|
| `SURVEY_RESPONSES` | Survey data with NPS scores |
| `MEETING_ATTENDANCE` | Meeting attendance with invitee details |
| `MEMBERSHIP_ONBOARDING` | Membership onboarding report |
| `SOCIAL_LISTENING_MENTIONS` | Social mentions with project mapping |
| `PAID_ADS` | Paid advertising metrics |
| `EMAIL_MARKETING` | Email campaign performance |

### `gold_individual_dashboard`

Purpose-built for the Individual Dashboard.

### `gold_insights`

| Table | Rows (approx) | Description |
|-------|---------------|-------------|
| `CONTRIBUTIONS_APPROXIMATION` | 6M | Contribution approximations for insights |

## Platinum Schemas (Pre-computed Reports Layer)

Dashboard-ready with time windows. Materialized as tables. Largest tables.

### `platinum_organization_dashboard`

| Table | Rows (approx) | Description |
|-------|---------------|-------------|
| `COMBINED_INFLUENCE_TR` | 144M | Combined technical influence with time ranges |
| `ECOSYSTEM_INFLUENCE_OVER_TIME` | 50M | Ecosystem influence time series |
| `PROJECT_ORGANIZATIONS_LEADERBOARD_BY_COMBINED_INFLUENCE` | 48M | Org leaderboard by combined influence |
| `COMBINED_INFLUENCE` | 37M | Combined influence scores |
| `PROJECT_ORGANIZATIONS_LEADERBOARD_BY_ECOSYSTEM_INFLUENCE` | 35M | Org leaderboard by ecosystem influence |
| `ECOSYSTEM_INFLUENCE_TR` | 13M | Ecosystem influence with time ranges |
| `ALL_EVENTS_WITH_ATTENDEES` | 12M | Events with all attendee details |
| `KEY_PROJECTS_PARTICIPANTS` | 11M | Key project participation data |
| `PROJECT_MEMBERSHIPS` | 6M | Project memberships pre-computed |
| `ALL_TNC_CERTIFICATES` | 3.8M | TNC certificates with time ranges |
| `ECOSYSTEM_INFLUENCE_LEADERBOARD` | 3.7M | Ecosystem influence rankings |
| `ALL_EVENTS_WITH_SPEAKERS` | 1.6M | Events with speaker details |
| `ALL_EVENTS_WITH_SPONSORSHIPS` | 447K | Events with sponsorship data |
| `ACCOUNT_MEMBERSIPS` | 8.2K | Account membership summary |
| `ACTIVE_ACCOUNT_MEMBERSHIPS` | 7.9K | Currently active memberships |
| `ALL_COLLABORATION_ACTIVITIES` | varies | Collaboration activity detail |
| `ALL_MEETUPS_WITH_ATTENDEES` | 2.2K | Meetup attendee details |
| `BOARD_MEETINGS` | 158 | Board meeting attendance metrics |
| `MEMBER_CONTRIBUTIONS` | varies | Member-level contribution metrics |
| `MEMBER_CONTRIBUTIONS_BY_PROJECT` | varies | Contributions broken by project |
| `MEMBER_CONTRIBUTIONS_BY_MONTH` | varies | Monthly contribution time series |
| `COMMIT_WTD_BY_PROJECT` | varies | Commit patterns (business/non-business hours) |
| `MEMBERS_BY_REGION` | varies | Member geographic distribution |
| `PROJECTS` | varies | Project list with commit counts |
| `ACCOUNT_ORGANIZATIONS` | varies | Account-to-org mapping |
| `MEMBERSHIP_ONBOARDING` | varies | Membership onboarding metrics |

### `platinum_individual_dashboard`

Pre-computed individual user metrics.

### `platinum_lfx_one`

| Table | Description |
|-------|-------------|
| `PROJECT_UNIQUE_CONTRIBUTORS_DAILY` | Daily unique contributors per project |
| `FOUNDATION_VALUE_CONCENTRATION` | Value concentration analysis |
| `FOUNDATION_UNIQUE_CONTRIBUTORS_DAILY` | Daily unique contributors per foundation |
| `FOUNDATION_TOTAL_PROJECTS_MONTHLY` | Monthly project counts per foundation |

### `platinum_insights`

| Table | Rows (approx) | Description |
|-------|---------------|-------------|
| `PLATFORMS_LEADERBOARD` | 35M | Platform activity leaderboard |
| `CONTRIBUTIONS_APPROXIMATION` | 8M | Contribution approximations |
| `ORG_PLATFORMS_ELEPHANT_FACTOR` | 5M | Elephant factor by org/platform |

### `platinum` (general)

Other platinum models not in a sub-domain.

| Table | Description |
|-------|-------------|
| `PAID_ADS_BY_MONTH` | Monthly paid ads metrics |
| `PAID_ADS_BY_CHANNEL_MONTH` | Monthly metrics by ad channel |
| `EVENT_REGISTRATIONS_PREDICTIONS` | Registration prediction models |
| `SOCIAL_LISTENING_FEED` | Social listening feed |

## Semantic Schema

### `semantic`

Semantic layer definitions (consumed via dbt Semantic Layer API, not direct SQL).

## Static Schema

### `static`

Seed data and reference tables loaded from CSV files.
