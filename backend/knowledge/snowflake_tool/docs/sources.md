# Data Sources

Raw data ingestion pipelines that feed the bronze layer. The agent should
rarely query source databases directly. Instead, query the bronze layer
schemas in `ANALYTICS`.

## Source Databases

| Source Name | Database | Schema | Loader | Description |
|-------------|----------|--------|--------|-------------|
| `kafka_ingest` | `kafka_ingest` | `community_management` | Kafka | CDP activities, members, orgs from CrowdDev |
| `fivetran_salesforce` | `fivetran_ingest` | `sfdc_connector_prod_salesforce` | Fivetran | Salesforce B2C accounts, projects, meetings |
| `fivetran_salesforce_b2b` | `fivetran_ingest` | `sfdc_connector_prod_salesforce_b2b` | Fivetran | Salesforce B2B accounts, opportunities, memberships |
| `fivetran_platform` | `fivetran_ingest` | `sfdc_connector_prod_platform` | Fivetran | LFX Platform events, committees, repos |
| `fivetran_crowd_dev` | `fivetran_ingest` | `crowd_prod_public` | Fivetran | CrowdDev activities (Fivetran mirror) |
| `fivetran_easycla` | `fivetran_ingest` | `DYNAMODB_PRODUCT_US_EAST_1` | Fivetran | EasyCLA signatures, companies |
| `fivetran_mentorship` | `fivetran_ingest` | `DYNAMODB_PRODUCT_US_EAST_1` | Fivetran | Mentorship programs, mentees |
| `fivetran_auth0` | `fivetran_ingest` | `auth0` | Fivetran | Auth0 user authentication data |
| `fivetran_dynamodb` | `fivetran_ingest` | `dynamodb` | Fivetran | Zoom meetings, surveys, GroupsIO |
| `fivetran_gsheets` | `fivetran_ingest` | `google_sheets` | Fivetran | Manual data from Google Sheets |
| `fivetran_gdrive` | `fivetran_ingest` | `google_drive` | Fivetran | EdX revenue share reports |
| `fivetran_cross_sell` | `fivetran_ingest` | `sfdc_connector_prod_cross_sell` | Fivetran | Cross-sell promotions |
| `fivetran_couponator` | `fivetran_ingest` | `couponator_prod_public` | Fivetran | Coupon data |
| `census_ti` | `census_ingest` | `ti_redshift` | Census | Training Institute courses, purchases |
| `hubspot` | `hubspot_ingest` | `v2_live` | Snowflake Share | HubSpot contacts, engagements, campaigns |
| `segment` | `segment_ingest` | `web_prod` | Segment | Web analytics page views, identifies |
| `google_ads` | `fivetran_ingest` | `google_ads` | Fivetran | Google Ads performance |
| `linkedin_ads` | `fivetran_ingest` | `linkedin_ads` | Fivetran | LinkedIn Ads performance |
| `microsoft_ads` | `fivetran_ingest` | `bing_ads` | Fivetran | Microsoft/Bing Ads performance |
| `reddit_ads` | `fivetran_ingest` | `reddit_ads` | Fivetran | Reddit Ads performance |
| `stripe` | `stripe_ingest` | `stripe` | Fivetran | Stripe payments, subscriptions |
| `raw` | `raw` | `repository_stats_prod` | Snowflake | Repository statistics |
| `brandwatch` | `airflow_ingest` | `brandwatch` | Airflow | Social listening data |
| `cision` | `airflow_ingest` | `cision` | Airflow | PR/media monitoring |
| `bevy` | `airflow_ingest` | `bevy` | Airflow | Community events and meetups |
| `edx` | `airflow_ingest` | `edx` | Airflow | EdX courses and enrollments |
| `sales_mql` | `raw` | `sales_mql` | Snowflake | Sales MQL dashboard data |

## Data Flow

```
Source DBs              Bronze                  Silver              Gold/Platinum
──────────────────────────────────────────────────────────────────────────────────

kafka_ingest    ──▶  bronze_kafka_crowd_dev  ──▶  silver_dim       ──▶  gold_*
fivetran_ingest ──▶  bronze_fivetran_*       ──▶  silver_fact      ──▶  platinum_*
census_ingest   ──▶  bronze_census_ti        ──▶
hubspot_ingest  ──▶  bronze_snowflake_hubspot──▶
segment_ingest  ──▶  bronze_segment          ──▶
airflow_ingest  ──▶  bronze_airflow/bevy     ──▶
stripe_ingest   ──▶  bronze_stripe           ──▶
```

## Key Source Tables (Most Referenced)

| Source Table | Bronze Location | What It Contains |
|--------------|-----------------|------------------|
| `kafka_ingest.activities` | `bronze_kafka_crowd_dev.ACTIVITIES` | Community development activities |
| `kafka_ingest.members` | `bronze_kafka_crowd_dev.MEMBERS` | Community member profiles |
| `kafka_ingest.organizations` | `bronze_kafka_crowd_dev.ORGANIZATIONS` | Organization profiles |
| `fivetran_salesforce_b2b.asset` | `bronze_fivetran_salesforce_b2b.ASSET` | Membership assets |
| `fivetran_salesforce_b2b.account` | `bronze_fivetran_salesforce_b2b.ACCOUNT` | B2B accounts |
| `fivetran_platform.event_registration` | `bronze_fivetran_platform.EVENT_REGISTRATION` | Event registrations |
| `fivetran_platform.event` | `bronze_fivetran_platform.EVENT` | Event definitions |
| `census_ti.purchases` | `bronze_census_ti.PURCHASES` | TI course purchases |
| `census_ti.certificates` | `bronze_census_ti.CERTIFICATES` | TI certificates |
