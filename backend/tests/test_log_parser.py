"""
Unit tests for services.log_parser -- LogCleaner, TestResultExtractor, and
the top-level parse_log_content function.
"""

import pytest

from services.log_parser import (
    LogCleaner,
    TestResultExtractor,
    parse_log_content,
)


# ===================================================================
# LogCleaner
# ===================================================================


class TestLogCleaner:
    """Tests for LogCleaner.clean()."""

    def test_removes_ansi_escape_codes(self):
        text = "\x1b[32m12:48:14\x1b[0m  1 of 25 PASS test_name"
        cleaned = LogCleaner.clean(text)
        assert "\x1b" not in cleaned
        assert "12:48:14" in cleaned

    def test_removes_bracket_color_codes(self):
        text = "[32m12:48:14[0m  1 of 25 PASS test_name"
        cleaned = LogCleaner.clean(text)
        assert "[32m" not in cleaned
        assert "[0m" not in cleaned

    def test_preserves_normal_text(self):
        text = "12:48:14  1 of 25 PASS test_name [PASS in 0.12s]"
        assert LogCleaner.clean(text) == text

    def test_handles_empty_string(self):
        assert LogCleaner.clean("") == ""

    def test_handles_multiple_escape_codes(self):
        text = "\x1b[31mERROR\x1b[0m \x1b[33mWARN\x1b[0m done"
        cleaned = LogCleaner.clean(text)
        assert cleaned == "ERROR WARN done"


# ===================================================================
# TestResultExtractor.extract_metadata
# ===================================================================


class TestExtractMetadata:
    """Tests for TestResultExtractor.extract_metadata()."""

    def test_extracts_run_timestamp(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        meta = extractor.extract_metadata("test.log")
        assert meta.run_timestamp == "12:48:00"

    def test_extracts_dbt_target(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        meta = extractor.extract_metadata("test.log")
        assert meta.dbt_target == "prod"

    def test_extracts_total_models(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        meta = extractor.extract_metadata("test.log")
        assert meta.total_models == 869

    def test_extracts_summary_counts(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        meta = extractor.extract_metadata("test.log")
        assert meta.total_pass == 5475
        assert meta.total_warn == 7
        assert meta.total_error == 44
        assert meta.total_skip == 0
        assert meta.total_tests == 5526

    def test_extracts_execution_time(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        meta = extractor.extract_metadata("test.log")
        assert meta.execution_secs == pytest.approx(1980.64)

    def test_sets_log_file(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        meta = extractor.extract_metadata("my_run.log")
        assert meta.log_file == "my_run.log"

    def test_defaults_when_fields_missing(self):
        lines = ["Some random text", "More text with no dbt patterns"]
        extractor = TestResultExtractor(lines)
        meta = extractor.extract_metadata("empty.log")
        assert meta.run_timestamp == ""
        assert meta.dbt_target == ""
        assert meta.total_models == 0
        assert meta.total_tests == 0
        assert meta.execution_secs == 0.0

    def test_extracts_selection_warnings(self):
        lines = [
            "The selection criterion 'tag:nightly' does not match any enabled nodes",
            "The selection criterion 'model_x' does not match any enabled nodes",
        ]
        extractor = TestResultExtractor(lines)
        meta = extractor.extract_metadata("test.log")
        assert len(meta.selection_warnings) == 2
        assert "tag:nightly" in meta.selection_warnings
        assert "model_x" in meta.selection_warnings


# ===================================================================
# TestResultExtractor.extract_results
# ===================================================================


class TestExtractResults:
    """Tests for TestResultExtractor.extract_results()."""

    def test_extracts_pass_result(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        results = extractor.extract_results()
        passes = [r for r in results if r.status == "PASS"]
        assert len(passes) >= 1
        first_pass = passes[0]
        assert first_pass.test_name == "not_null_stg_users_user_id"
        assert first_pass.failure_count is None
        assert first_pass.duration_secs == pytest.approx(0.12)

    def test_extracts_fail_result_with_count(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        results = extractor.extract_results()
        fails = [r for r in results if r.status == "FAIL"]
        assert len(fails) == 1
        assert fails[0].test_name == "relationships_orders_user_id__id__ref_users_"
        assert fails[0].failure_count == 5
        assert fails[0].duration_secs == pytest.approx(0.34)

    def test_extracts_warn_result_with_count(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        results = extractor.extract_results()
        warns = [r for r in results if r.status == "WARN"]
        assert len(warns) == 1
        assert warns[0].test_name == "unique_stg_products_sku"
        assert warns[0].failure_count == 2

    def test_extracts_error_result(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        results = extractor.extract_results()
        errors = [r for r in results if r.status == "ERROR"]
        assert len(errors) == 1
        assert "unique_combination_of_columns" in errors[0].test_name

    def test_extracts_sequence_numbers(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        results = extractor.extract_results()
        seq_nums = [r.sequence_num for r in results]
        assert 1 in seq_nums
        assert 2 in seq_nums
        assert 3 in seq_nums

    def test_extracts_timestamps(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        results = extractor.extract_results()
        for r in results:
            assert r.timestamp != ""
            assert ":" in r.timestamp

    def test_deduplicates_results(self):
        lines = [
            "12:00:00  1 of 5 PASS test_a [PASS in 0.10s]",
            "12:00:01  1 of 5 PASS test_a [PASS in 0.10s]",  # duplicate seq+name
            "12:00:02  2 of 5 PASS test_b [PASS in 0.20s]",
        ]
        extractor = TestResultExtractor(lines)
        results = extractor.extract_results()
        names = [r.test_name for r in results]
        assert names.count("test_a") == 1
        assert names.count("test_b") == 1

    def test_handles_empty_log(self):
        extractor = TestResultExtractor([])
        results = extractor.extract_results()
        assert results == []

    def test_extracts_unit_test_results(self):
        lines = [
            "12:00:00  1 of 3 PASS my_model::test_unit_check [PASS in 0.15s]",
            "12:00:01  2 of 3 ERROR another_model::test_something [ERROR in 0.02s]",
        ]
        extractor = TestResultExtractor(lines)
        results = extractor.extract_results()
        assert len(results) == 2
        assert results[0].test_name == "my_model::test_unit_check"
        assert results[0].status == "PASS"
        assert results[1].test_name == "another_model::test_something"
        assert results[1].status == "ERROR"


# ===================================================================
# TestResultExtractor.extract_error_details
# ===================================================================


class TestExtractErrorDetails:
    """Tests for TestResultExtractor.extract_error_details()."""

    def test_extracts_failure_detail(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        details = extractor.extract_error_details()
        failures = [d for d in details if d.severity == "Failure"]
        assert len(failures) == 1
        f = failures[0]
        assert f.test_name == "relationships_orders_user_id__id__ref_users_"
        assert f.source_file == "models/silver/fact/schema.yml"

    def test_extracts_warning_detail(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        details = extractor.extract_error_details()
        warnings = [d for d in details if d.severity == "Warning"]
        assert len(warnings) == 1
        w = warnings[0]
        assert w.test_name == "unique_stg_products_sku"
        assert w.source_file == "models/bronze/staging/schema.yml"

    def test_extracts_failure_count(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        details = extractor.extract_error_details()
        failure = next(d for d in details if d.severity == "Failure")
        assert failure.failure_count == 5

    def test_extracts_failure_config(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        details = extractor.extract_error_details()
        failure = next(d for d in details if d.severity == "Failure")
        assert "fail if" in failure.failure_config

    def test_extracts_compiled_sql(self, sample_log_lines):
        extractor = TestResultExtractor(sample_log_lines)
        details = extractor.extract_error_details()
        failure = next(d for d in details if d.severity == "Failure")
        assert "target/compiled/" in failure.compiled_sql
        assert failure.compiled_sql.endswith(".sql")

    def test_handles_log_without_errors(self):
        lines = [
            "12:00:00  1 of 5 PASS test_a [PASS in 0.10s]",
            "12:00:01  2 of 5 PASS test_b [PASS in 0.20s]",
        ]
        extractor = TestResultExtractor(lines)
        details = extractor.extract_error_details()
        assert details == []


# ===================================================================
# TestResultExtractor._parse_status (static helper)
# ===================================================================


class TestParseStatus:
    """Tests for TestResultExtractor._parse_status()."""

    def test_pass_status(self):
        status, count = TestResultExtractor._parse_status("PASS")
        assert status == "PASS"
        assert count is None

    def test_fail_with_count(self):
        status, count = TestResultExtractor._parse_status("FAIL 5")
        assert status == "FAIL"
        assert count == 5

    def test_warn_with_count(self):
        status, count = TestResultExtractor._parse_status("WARN 12")
        assert status == "WARN"
        assert count == 12

    def test_error_status(self):
        status, count = TestResultExtractor._parse_status("ERROR")
        assert status == "ERROR"
        assert count is None


# ===================================================================
# parse_log_content (integration)
# ===================================================================


class TestParseLogContent:
    """Integration tests for the top-level parse_log_content function."""

    def test_returns_three_tuple(self, sample_log_content):
        result = parse_log_content("test.log", sample_log_content)
        assert isinstance(result, tuple)
        assert len(result) == 3

    def test_metadata_populated(self, sample_log_content):
        meta, _, _ = parse_log_content("test.log", sample_log_content)
        assert meta.log_file == "test.log"
        assert meta.dbt_target == "prod"
        assert meta.total_pass == 5475
        assert meta.execution_secs > 0

    def test_results_populated(self, sample_log_content):
        _, results, _ = parse_log_content("test.log", sample_log_content)
        assert len(results) > 0
        statuses = {r.status for r in results}
        assert "PASS" in statuses
        assert "FAIL" in statuses

    def test_results_classified(self, sample_log_content):
        _, results, _ = parse_log_content("test.log", sample_log_content)
        for r in results:
            assert r.test_type != "", f"{r.test_name} has no test_type"

    def test_error_details_populated(self, sample_log_content):
        _, _, details = parse_log_content("test.log", sample_log_content)
        assert len(details) > 0
        severities = {d.severity for d in details}
        assert "Failure" in severities

    def test_handles_empty_content(self):
        meta, results, details = parse_log_content("empty.log", "")
        assert meta.log_file == "empty.log"
        assert results == []
        assert details == []

    def test_handles_non_dbt_content(self):
        meta, results, details = parse_log_content(
            "random.log", "This is not a dbt log at all.\nNo patterns here."
        )
        assert meta.log_file == "random.log"
        assert results == []
        assert details == []
