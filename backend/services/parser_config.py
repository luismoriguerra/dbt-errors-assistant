"""
Parser configuration -- externalized constants for dbt log classification.

Edit these values to match your dbt project's structure without touching
the parser logic itself.
"""

# Ordered list of (prefix, label) used to classify test type from test name.
# Checked in order; first match wins.  Longer / more specific prefixes must
# come before shorter ones to avoid false matches (e.g. "unique" must come
# after "unique_combination").
TEST_TYPE_PREFIXES: list[tuple[str, str]] = [
    # dbt_utils package
    ("dbt_utils_unique_combination_of_columns", "unique_combination"),
    ("dbt_utils_not_empty_string", "not_empty_string"),
    ("dbt_utils_relationships_where", "relationships_where"),
    ("dbt_utils_accepted_range", "accepted_range"),
    ("dbt_utils_expression_is_true", "expression_is_true"),
    ("dbt_utils_recency", "recency"),
    ("dbt_utils_at_least_one", "at_least_one"),
    ("dbt_utils_not_constant", "not_constant"),
    ("dbt_utils_cardinality_equality", "cardinality_equality"),
    ("dbt_utils_not_null_proportion", "not_null_proportion"),
    ("dbt_utils_sequential_values", "sequential_values"),
    ("dbt_utils_equality", "equality"),
    # dbt_expectations package
    ("dbt_expectations_expect_column_values_to_not_be_null", "expect_not_null"),
    ("dbt_expectations_expect_column_values_to_be_unique", "expect_unique"),
    ("dbt_expectations_expect_column_values_to_be_in_set", "expect_in_set"),
    ("dbt_expectations_expect_column_values_to_be_between", "expect_between"),
    ("dbt_expectations_expect_column_to_exist", "expect_column_exists"),
    ("dbt_expectations_expect_table_row_count_to_be_between", "expect_row_count"),
    ("dbt_expectations_expect_column_distinct_count_to_be_greater_than", "expect_distinct_count"),
    ("dbt_expectations_expect_column_values_to_match_regex", "expect_regex_match"),
    ("dbt_expectations_expect_column_values_to_be_of_type", "expect_type"),
    ("dbt_expectations_", "dbt_expectations"),  # catch-all for remaining dbt_expectations
    # elementary package
    ("elementary_volume_anomalies", "volume_anomalies"),
    ("elementary_freshness_anomalies", "freshness_anomalies"),
    ("elementary_dimension_anomalies", "dimension_anomalies"),
    ("elementary_column_anomalies", "column_anomalies"),
    ("elementary_all_columns_anomalies", "all_columns_anomalies"),
    ("elementary_schema_changes", "schema_changes"),
    ("elementary_", "elementary"),  # catch-all for remaining elementary tests
    # audit_helper package
    ("audit_helper_compare_queries", "compare_queries"),
    ("audit_helper_compare_column_values", "compare_column_values"),
    ("audit_helper_compare_relations", "compare_relations"),
    ("audit_helper_compare_all_columns", "compare_all_columns"),
    ("audit_helper_", "audit_helper"),  # catch-all for remaining audit_helper
    # Other common tests
    ("compare_model_counts", "compare_model_counts"),
    ("source_freshness", "source_freshness"),
    ("accepted_values", "accepted_values"),
    ("not_null", "not_null"),
    ("unique", "unique"),
    ("relationships", "relationships"),
]

# Data layer keywords matched against test name + source file path.
# Includes both medallion architecture names and common dbt conventions.
LAYER_KEYWORDS: list[str] = [
    # Medallion architecture
    "bronze",
    "silver",
    "gold",
    "platinum",
    # Common dbt naming conventions
    "staging",
    "intermediate",
    "marts",
    "raw",
    "source",
    "base",
]

# Known domain subdirectory names (matched in source file paths).
DOMAIN_DIRECTORIES: list[str] = [
    "organization_dashboard",
    "individual_dashboard",
    "reporting",
    "fact",
    "dim",
    "bevy",
    "census_ti",
    "stripe",
    "semantic",
]

# Domain hints matched against the lowercased test name as a fallback.
DOMAIN_HINTS: list[str] = [
    "organization_dashboard",
    "individual_dashboard",
    "reporting",
    "email_marketing",
    "membership",
    "crowd_dev",
    "mentorship",
    "mentee",
    "event_registration",
    "mailing_list",
    "webinar",
    "meeting",
    "code_contribution",
    "github_stars",
    "stripe",
    "bevy",
    "census_ti",
    "survey",
    "easycla",
]
