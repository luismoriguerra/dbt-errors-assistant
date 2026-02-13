import pytest
import scenario
from dotenv import load_dotenv

from services.log_parser import ErrorDetail, RunMetadata, TestResult

load_dotenv()


def pytest_configure(config):
    """Register custom markers and configure scenario defaults."""
    scenario.configure(
        default_model="bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
        cache_key="v1",
    )


# ---------------------------------------------------------------------------
# Shared fixtures for unit tests
# ---------------------------------------------------------------------------

SAMPLE_LOG_LINES = """\
12:48:00  Running with dbt=1.7.0
12:48:01  Found 869 models, 12 snapshots, 1 analysis, 5522 data tests, 6 macros
12:48:02  Concurrency: 16 threads (target='prod')
12:48:14  1 of 25 PASS not_null_stg_users_user_id [PASS in 0.12s]
12:48:15  2 of 25 FAIL 5 relationships_orders_user_id__id__ref_users_ [FAIL 5 in 0.34s]
12:48:16  3 of 25 WARN 2 unique_stg_products_sku [WARN 2 in 0.08s]
12:48:17  4 of 25 PASS accepted_values_orders_status__pending__shipped__cancelled [PASS in 0.15s]
12:48:18  5 of 25 ERROR dbt_utils_unique_combination_of_columns_silver_fact_sales_order_id__line_id [ERROR in 0.05s]
12:48:19  6 of 25 PASS not_null_bronze_stripe_payments_payment_id [PASS in 0.10s]
12:48:20  7 of 25 PASS my_model::test_unit_revenue [PASS in 0.20s]

Failure in test relationships_orders_user_id__id__ref_users_ (models/silver/fact/schema.yml)
  Got 5 results, configured to fail if != 0
  compiled code at target/compiled/project/models/silver/fact/relationships_orders.sql
some other context line
another context line
yet another line
still more context
end of failure block

Warning in test unique_stg_products_sku (models/bronze/staging/schema.yml)
  Got 2 results, configured to warn if != 0
  compiled code at target/compiled/project/models/bronze/staging/unique_stg_products.sql

Done. PASS=5475 WARN=7 ERROR=44 SKIP=0 NO-OP=0 TOTAL=5526
Finished running 5 hooks, 869 models, 5522 tests, 12 snapshots in 0 hours 33 minutes and 0.64 seconds (1980.64s).
""".strip()


@pytest.fixture
def sample_log_content() -> str:
    """A realistic multi-line dbt log for parser tests."""
    return SAMPLE_LOG_LINES


@pytest.fixture
def sample_log_lines() -> list[str]:
    """Pre-split and pre-cleaned log lines."""
    return SAMPLE_LOG_LINES.splitlines()


@pytest.fixture
def sample_run_metadata() -> RunMetadata:
    """Pre-built RunMetadata for tests that need one."""
    return RunMetadata(
        log_file="test_run.log",
        run_timestamp="12:48:00",
        dbt_target="prod",
        total_models=869,
        total_tests=5526,
        total_pass=5475,
        total_fail=44,
        total_warn=7,
        total_error=44,
        total_skip=0,
        execution_secs=1980.64,
    )


@pytest.fixture
def sample_test_results() -> list[TestResult]:
    """A small set of parsed TestResult objects."""
    return [
        TestResult(
            test_name="not_null_stg_users_user_id",
            status="PASS",
            duration_secs=0.12,
            sequence_num=1,
            timestamp="12:48:14",
        ),
        TestResult(
            test_name="relationships_orders_user_id__id__ref_users_",
            status="FAIL",
            failure_count=5,
            duration_secs=0.34,
            sequence_num=2,
            timestamp="12:48:15",
        ),
        TestResult(
            test_name="unique_stg_products_sku",
            status="WARN",
            failure_count=2,
            duration_secs=0.08,
            sequence_num=3,
            timestamp="12:48:16",
        ),
    ]


@pytest.fixture
def sample_error_details() -> list[ErrorDetail]:
    """A small set of parsed ErrorDetail objects."""
    return [
        ErrorDetail(
            test_name="relationships_orders_user_id__id__ref_users_",
            severity="Failure",
            source_file="models/silver/fact/schema.yml",
            failure_count=5,
            failure_config="configured to fail if != 0",
            compiled_sql="target/compiled/project/models/silver/fact/relationships_orders.sql",
        ),
        ErrorDetail(
            test_name="unique_stg_products_sku",
            severity="Warning",
            source_file="models/bronze/staging/schema.yml",
            failure_count=2,
            failure_config="configured to warn if != 0",
            compiled_sql="target/compiled/project/models/bronze/staging/unique_stg_products.sql",
        ),
    ]
