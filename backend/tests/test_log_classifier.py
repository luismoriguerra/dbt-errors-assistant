"""
Unit tests for services.log_parser -- TestClassifier.

Tests classification of test type, data layer, domain, and model extraction.
"""

import pytest

from services.log_parser import ErrorDetail, TestClassifier, TestResult
from services.parser_config import (
    DOMAIN_DIRECTORIES,
    DOMAIN_HINTS,
    LAYER_KEYWORDS,
    TEST_TYPE_PREFIXES,
)


@pytest.fixture
def classifier() -> TestClassifier:
    """A classifier using production configuration."""
    return TestClassifier()


# ===================================================================
# _classify_type
# ===================================================================


class TestClassifyType:
    """Tests for TestClassifier._classify_type()."""

    def test_not_null(self, classifier):
        assert classifier._classify_type("not_null_users_user_id") == "not_null"

    def test_unique(self, classifier):
        assert classifier._classify_type("unique_orders_order_id") == "unique"

    def test_relationships(self, classifier):
        assert (
            classifier._classify_type("relationships_orders_user_id__id__ref_users_")
            == "relationships"
        )

    def test_accepted_values(self, classifier):
        assert (
            classifier._classify_type(
                "accepted_values_orders_status__pending__shipped"
            )
            == "accepted_values"
        )

    def test_unique_combination(self, classifier):
        assert (
            classifier._classify_type(
                "dbt_utils_unique_combination_of_columns_model_a__b"
            )
            == "unique_combination"
        )

    def test_not_empty_string(self, classifier):
        assert (
            classifier._classify_type("dbt_utils_not_empty_string_model_col")
            == "not_empty_string"
        )

    def test_relationships_where(self, classifier):
        assert (
            classifier._classify_type("dbt_utils_relationships_where_model_col")
            == "relationships_where"
        )

    def test_compare_model_counts(self, classifier):
        assert (
            classifier._classify_type("compare_model_counts_model_a_model_b")
            == "compare_model_counts"
        )

    def test_custom_fallback(self, classifier):
        assert classifier._classify_type("my_custom_test_something") == "custom"

    def test_unit_test(self, classifier):
        assert classifier._classify_type("my_model::test_revenue") == "unit_test"

    def test_prefix_order_matters(self, classifier):
        """Longer prefixes should match first when configured before shorter ones."""
        # dbt_utils_relationships_where is checked before relationships
        assert (
            classifier._classify_type("dbt_utils_relationships_where_x")
            == "relationships_where"
        )

    def test_case_insensitive(self, classifier):
        assert classifier._classify_type("NOT_NULL_users_id") == "not_null"
        assert classifier._classify_type("UNIQUE_orders_id") == "unique"


# ===================================================================
# _classify_layer
# ===================================================================


class TestClassifyLayer:
    """Tests for TestClassifier._classify_layer()."""

    def test_bronze_from_name(self, classifier):
        assert classifier._classify_layer("not_null_bronze_users_id", "") == "bronze"

    def test_silver_from_source_file(self, classifier):
        assert (
            classifier._classify_layer(
                "some_test", "models/silver/fact/schema.yml"
            )
            == "silver"
        )

    def test_gold_from_name(self, classifier):
        assert classifier._classify_layer("unique_gold_metrics_id", "") == "gold"

    def test_platinum_from_source(self, classifier):
        assert (
            classifier._classify_layer(
                "test_x", "models/platinum/reporting/schema.yml"
            )
            == "platinum"
        )

    def test_staging_layer(self, classifier):
        """'staging' is now a recognized layer keyword."""
        assert (
            classifier._classify_layer("my_custom_test", "models/staging/schema.yml")
            == "staging"
        )

    def test_other_fallback(self, classifier):
        assert (
            classifier._classify_layer("my_custom_test", "models/custom/schema.yml")
            == "other"
        )

    def test_combined_name_and_path(self, classifier):
        """Layer can be found in either name or source_file."""
        assert (
            classifier._classify_layer("test_x", "path/to/bronze/schema.yml")
            == "bronze"
        )


# ===================================================================
# _classify_domain
# ===================================================================


class TestClassifyDomain:
    """Tests for TestClassifier._classify_domain()."""

    def test_domain_from_directory(self, classifier):
        assert (
            classifier._classify_domain(
                "test_x", "models/silver/fact/schema.yml"
            )
            == "fact"
        )

    def test_domain_from_dim_directory(self, classifier):
        assert (
            classifier._classify_domain(
                "test_x", "models/silver/dim/schema.yml"
            )
            == "dim"
        )

    def test_domain_from_models_subfolder(self, classifier):
        """Falls back to folder after models/<layer>/."""
        assert (
            classifier._classify_domain(
                "test_x", "path/models/silver/my_domain/schema.yml"
            )
            == "my_domain"
        )

    def test_domain_from_hint_in_name(self, classifier):
        assert (
            classifier._classify_domain("not_null_stripe_customer_id", "")
            == "stripe"
        )

    def test_dynamic_domain_from_name(self, classifier):
        """Dynamic extraction from test name when no hint or source_file."""
        assert classifier._classify_domain("test_x", "") == "test_x"

    def test_other_fallback(self, classifier):
        """Returns 'other' when name is too short for dynamic extraction."""
        assert classifier._classify_domain("ab", "") == "other"

    def test_domain_hint_membership(self, classifier):
        assert (
            classifier._classify_domain(
                "not_null_membership_user_status", ""
            )
            == "membership"
        )

    def test_backslash_paths(self, classifier):
        """Windows-style paths should also work."""
        assert (
            classifier._classify_domain(
                "test_x", "models\\silver\\reporting\\schema.yml"
            )
            == "reporting"
        )

    def test_skips_file_extensions_as_domain(self, classifier):
        """A .yml or .sql file should not be treated as a domain."""
        result = classifier._classify_domain(
            "test_x", "models/silver/schema.yml"
        )
        assert result != "schema.yml"


# ===================================================================
# _extract_model
# ===================================================================


class TestExtractModel:
    """Tests for TestClassifier._extract_model()."""

    def test_strips_not_null_prefix(self, classifier):
        model = classifier._extract_model("not_null_users_user_id", "not_null")
        assert model == "users_user_id"

    def test_strips_unique_prefix(self, classifier):
        model = classifier._extract_model("unique_orders_order_id", "unique")
        assert model == "orders_order_id"

    def test_strips_relationships_prefix(self, classifier):
        model = classifier._extract_model(
            "relationships_orders_user_id__id__ref_users_",
            "relationships",
        )
        assert model == "orders_user_id"

    def test_handles_double_underscore_separator(self, classifier):
        """Everything after __ is treated as column/key suffix and stripped."""
        model = classifier._extract_model(
            "accepted_values_orders_status__pending__shipped", "accepted_values"
        )
        assert model == "orders_status"

    def test_unit_test_model_extraction(self, classifier):
        model = classifier._extract_model("my_model::test_revenue", "unit_test")
        assert model == "my_model"

    def test_custom_test_returns_full_name(self, classifier):
        model = classifier._extract_model("my_custom_check", "custom")
        assert model == "my_custom_check"


# ===================================================================
# TestClassifier.classify (integration)
# ===================================================================


class TestClassifyIntegration:
    """Integration tests for TestClassifier.classify()."""

    def test_classifies_all_fields(self, classifier):
        results = [
            TestResult(
                test_name="not_null_stg_users_user_id",
                status="PASS",
            ),
            TestResult(
                test_name="relationships_orders_user_id__id__ref_users_",
                status="FAIL",
                failure_count=5,
            ),
        ]
        error_details = [
            ErrorDetail(
                test_name="relationships_orders_user_id__id__ref_users_",
                severity="Failure",
                source_file="models/silver/fact/schema.yml",
            ),
        ]

        classifier.classify(results, error_details)

        # First result: classified by name only (no error detail)
        assert results[0].test_type == "not_null"
        assert results[0].model_name != ""

        # Second result: classified with source_file from error detail
        assert results[1].test_type == "relationships"
        assert results[1].data_layer == "silver"
        assert results[1].domain == "fact"

    def test_handles_empty_lists(self, classifier):
        classifier.classify([], [])  # should not raise

    def test_results_without_matching_errors(self, classifier):
        results = [
            TestResult(test_name="not_null_users_id", status="PASS"),
        ]
        classifier.classify(results, [])
        assert results[0].test_type == "not_null"
        assert results[0].data_layer != ""
        assert results[0].domain != ""
        assert results[0].model_name != ""
