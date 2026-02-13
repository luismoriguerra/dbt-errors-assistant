# Column Reference

Detailed column definitions for the most commonly queried tables.

## Conventions

- **Primary keys** end in `_key` or `_pk` (always unique, never null)
- **Timestamps** end in `_ts` (UTC normalized)
- **Dates** end in `_date`
- **Booleans** prefixed with `is_` or `has_`
- **PII columns** are marked below; avoid returning them unless explicitly requested

---

## Platinum: Organization Dashboard

### `COMBINED_INFLUENCE_TR`

Pre-computed combined (ecosystem + technical) influence with time ranges.

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique surrogate key |
| `account_id` | string | LFX organization account ID |
| `account_name` | string | Organization name |
| `project_id` | string | LFX project ID |
| `project_name` | string | Project name |
| `foundation_id` | string | Foundation ID |
| `foundation_name` | string | Foundation name |
| `influence_score` | number | Combined influence score |
| `time_range_name` | string | `current_year`, `last_year`, `alltime`, etc. |
| `aggregation_type` | string | `single account` or `account group` |

### `MEMBER_CONTRIBUTIONS`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `member_id` | string | CrowdDev member ID |
| `member_display_name` | string | Display name |
| `lfx_user_id` | string | LFX user ID |
| `user_name` | string | Username (from LFID or GitHub) |
| `user_photo_url` | string | Profile photo URL |
| `github` | string | GitHub username |
| `linkedin` | string | LinkedIn profile |
| `twitter` | string | Twitter handle |
| `country` | string | Country name |
| `member_email` | string | **PII** - Email address |
| `job_title` | string | Current job title |
| `org_affiliation` | array | Organization work history |
| `account_id` | string | LFX account ID |
| `account_name` | string | Organization name |
| `organization_logo` | string | Org logo URL |
| `parent_id` | string | Conglomerate parent account ID |
| `contribution_count` | integer | Total contributions |
| `commit_count` | integer | Total commits |
| `maintain_count` | integer | Maintainer activities |
| `review_count` | integer | Code reviews |
| `collaboration_count` | integer | Collaboration activities |
| `is_committer` | boolean | Has commit activity |
| `is_maintainer` | boolean | Has maintainer role |
| `is_reviewer` | boolean | Has review activity |
| `is_contributor` | boolean | Has contribution activity |
| `is_collaboration` | boolean | Has collaboration activity |
| `last_activity_ts` | timestamp | Last activity timestamp |
| `time_range_name` | string | Time range filter |
| `is_current_employer` | boolean | Is current employer |
| `highest_type` | string | `Maintainer`, `Contributor`, or `Collaborator` |

### `MEMBER_CONTRIBUTIONS_BY_PROJECT`

Same as `MEMBER_CONTRIBUTIONS` plus:

| Column | Type | Description |
|--------|------|-------------|
| `foundation_id` | string | Foundation ID |
| `foundation_name` | string | Foundation name |
| `foundation_logo` | string | Foundation logo URL |
| `project_type` | string | `project` or `foundation` |
| `member_contribution_per` | number | Contribution percentage |
| `first_activity_ts` | timestamp | First activity timestamp |
| `last_platform` | string | Last platform used |

### `MEMBER_CONTRIBUTIONS_BY_MONTH`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `member_id` | string | CrowdDev member ID |
| `account_id` | string | LFX account ID |
| `account_name` | string | Organization name |
| `parent_id` | string | Conglomerate parent account ID |
| `year` | integer | Year from activity |
| `month` | integer | Month from activity |
| `quarter` | integer | Quarter from activity |
| `span_date` | date | Time period date |
| `contribution_count` | integer | Total contributions |
| `pr_merged_count` | integer | Merged pull requests |
| `pr_opened_count` | integer | Opened pull requests |
| `issue_opened_count` | integer | Opened issues |
| `issue_closed_count` | integer | Closed issues |
| `commit_count` | integer | Commits |
| `time_range_name` | string | Time range filter |

### `COMMIT_WTD_BY_PROJECT`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `account_id` | string | LFX account ID |
| `project_id` | string | LFX project ID |
| `month` | integer | Month |
| `quarter` | integer | Quarter |
| `year` | integer | Year |
| `span_date` | date | Period date |
| `business_hours_commits` | integer | Commits during 8AM-5PM |
| `non_business_hours_commits` | integer | Commits outside 8AM-5PM |
| `weekend_commits` | integer | Weekend commits |
| `time_range_name` | string | Time range filter |
| `aggregation_type` | string | `account` or `account-group` |

### `MEMBERS_BY_REGION`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `account_id` | string | LFX account ID |
| `project_id` | string | LFX project ID |
| `country` | string | Country name |
| `member_count` | integer | Members in that country |
| `time_range_name` | string | Time range filter |
| `aggregation_type` | string | `account` or `account-group` |
| `is_all_projects` | boolean | True if aggregate across all projects |

### `ALL_EVENTS_WITH_ATTENDEES`

| Column | Type | Description |
|--------|------|-------------|
| `account_id` | string | LFX account ID |
| `account_name` | string | Organization name |
| `user_id` | string | LFX user ID |
| `event_id` | string | Event ID |
| `event_name` | string | Event name |
| `registration_ts` | timestamp | Registration timestamp |
| `project_id` | string | Project ID |
| `foundation_id` | string | Foundation ID |

### `BOARD_MEETINGS`

| Column | Type | Description |
|--------|------|-------------|
| `project_id` | string | LFX project ID |
| `account_id` | string | LFX account ID |
| `meeting_invitations_*` | integer | Invitations per time range |
| `meeting_attendance_*` | integer | Attendance per time range |
| `attendance_percentage_*` | number | Attendance % per time range |

---

## Silver: Dimensions

### `silver_dim.MEMBERSHIPS`

| Column | Type | Description |
|--------|------|-------------|
| `asset_id` | string | Unique membership asset ID |
| `created_ts` | timestamp | Creation timestamp |
| `opportunity_id` | string | Salesforce opportunity |
| `account_id` | string | Account ID |
| `product_id` | string | Product ID |
| `membership_id` | string | Membership ID |
| `auto_renew` | boolean | Auto-renewal flag |
| `project_id` | string | Project ID |
| `install_date` | date | Membership start date |
| `start_date` | date | Period start |
| `end_date` | date | Period end |
| `membership_status` | string | `Active`, `Expired`, `Purchased` |
| `membership_tier` | string | `Silver`, `Gold`, `Platinum`, etc. |
| `membership_length` | integer | Duration in days |
| `membership_price` | number | Full price |
| `current_paid_price` | number | Actual paid price |
| `opp_type` | string | `New Business`, `Renewal` |
| `is_first_membership` | boolean | First membership flag |
| `is_currently_active` | boolean | Currently active flag |
| `churn_risk` | string | `High`, `Medium`, `Low` |
| `account_name` | string | Account name |
| `account_domain` | string | Account domain |
| `project_name` | string | Project name |
| `project_slug` | string | URL slug |
| `is_churned` | boolean | Churned flag |
| `churn_date` | date | Churn date |
| `has_renewed` | boolean | Has renewed flag |

### `silver_dim.PROJECT_SEGMENTS`

| Column | Type | Description |
|--------|------|-------------|
| `project_id` | string | LFX project ID |
| `project_name` | string | Project name |
| `project_slug` | string | URL slug |
| `segment_id` | string | Segment ID |
| `foundation_id` | string | Foundation ID |
| `foundation_name` | string | Foundation name |
| `is_active` | boolean | Active flag |
| `project_type` | string | `project`, `foundation` |

### `silver_dim.ORGANIZATIONS`

| Column | Type | Description |
|--------|------|-------------|
| `organization_id` | string | CrowdDev org ID |
| `organization_name` | string | Organization display name |
| `domain` | string | Primary domain |
| `github_url` | string | GitHub org URL |
| `linkedin_url` | string | LinkedIn URL |
| `twitter_url` | string | Twitter URL |
| `website` | string | Official website |
| `logo` | string | Logo URL |

### `silver_dim.COMMITTEE`

| Column | Type | Description |
|--------|------|-------------|
| `committee_id` | string | Committee ID |
| `committee_name` | string | Committee name |
| `committee_type` | string | `Ambassador`, `Board`, `Maintainers`, etc. |
| `committee_description` | string | Purpose description |
| `project_id` | string | Project ID |
| `project_name` | string | Project name |
| `is_voting_enabled` | boolean | Voting enabled |
| `is_board_member` | boolean | Board member flag |

---

## Gold: Organization Dashboard

### `gold_organization_dashboard.CODE_CONTRIBUTIONS`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `account_id` | string | LFX account ID |
| `account_name` | string | Organization name |
| `project_count` | integer | Number of contributed projects |
| `contribution_count` | integer | Total code contributions |
| `commit_count` | integer | Total commits |
| `pull_request_count` | integer | Total PRs |
| `review_count` | integer | Total reviews |
| `issue_count` | integer | Total issues |
| `lines_added_count` | integer | Lines added |
| `lines_deleted_count` | integer | Lines deleted |
| `maintainers_count` | integer | Unique maintainers |
| `contributors_count` | integer | Unique contributors |
| `time_range_name` | string | Time range filter |
| `aggregation_type` | string | Aggregation level |

### `gold_organization_dashboard.EVENT_REGISTRATIONS`

| Column | Type | Description |
|--------|------|-------------|
| `registration_id` | string | Unique registration |
| `account_id` | string | LFX account ID |
| `account_name` | string | Organization name |
| `user_id` | string | LFX user ID |
| `user_name` | string | **PII** - User name |
| `user_email` | string | **PII** - User email |
| `registration_ts` | timestamp | Registration timestamp |
| `event_name` | string | Event name |
| `event_id` | string | Event ID |
| `event_start_date` | date | Event start |
| `event_end_date` | date | Event end |
| `event_category` | string | Event category |
| `event_attendance_type` | string | In-person, virtual |
| `event_city` | string | Event city |
| `event_country` | string | Event country |
| `is_event_speaker` | boolean | Speaker flag |
| `user_attended` | boolean | Attended flag |
| `project_id` | string | Project ID |
| `foundation_id` | string | Foundation ID |
| `source` | string | `cvent`, `regfox`, `bevy` |

---

## Gold: Reporting

### `gold_reporting.MEETING_ATTENDANCE`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `meeting_id` | string | Meeting ID |
| `meeting_name` | string | Meeting name |
| `committee_id` | string | Committee ID |
| `committee_name` | string | Committee name |
| `committee_type` | string | Committee type |
| `project_id` | string | Project ID |
| `project_name` | string | Project name |
| `meeting_date` | date | Meeting date |
| `invitee_full_name` | string | **PII** - Full name |
| `invitee_lf_user_id` | string | LF user ID |
| `invitee_email` | string | **PII** - Email |
| `account_id` | string | Account ID |
| `account_name` | string | Organization name |
| `membership_tier` | string | Membership tier |
| `invitee_attended` | boolean | Attended flag |
| `voting_status` | string | `Voting Rep`, `Alternate Voting Rep`, `All Reps` |

### `gold_reporting.SURVEY_RESPONSES`

| Column | Type | Description |
|--------|------|-------------|
| `_key` | string | Unique key |
| `survey_id` | string | Survey ID |
| `survey_title` | string | Survey title |
| `project_name` | string | Mapped project |
| `account_id` | string | Organization |
| `account_name` | string | Organization name |
| `membership_tier` | string | Org tier |
| `question_text` | string | Question |
| `answer_text` | string | Response text |
| `nps_category` | string | `Promoter`, `Passive`, `Detractor` |
| `nps_value` | integer | NPS score (-100 to 100) |
| `survey_cohort_date` | date | Survey cohort date |
