"""
Parser configuration -- externalized constants for dbt log classification.

Edit these values to match your dbt project's structure without touching
the parser logic itself.
"""

# Ordered list of (prefix, label) used to classify test type from test name.
# Checked in order; first match wins.
TEST_TYPE_PREFIXES: list[tuple[str, str]] = [
    ("dbt_utils_unique_combination_of_columns", "unique_combination"),
    ("dbt_utils_not_empty_string", "not_empty_string"),
    ("dbt_utils_relationships_where", "relationships_where"),
    ("compare_model_counts", "compare_model_counts"),
    ("accepted_values", "accepted_values"),
    ("not_null", "not_null"),
    ("unique", "unique"),
    ("relationships", "relationships"),
]

# Data layer keywords matched against test name + source file path.
LAYER_KEYWORDS: list[str] = ["bronze", "silver", "gold", "platinum"]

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
