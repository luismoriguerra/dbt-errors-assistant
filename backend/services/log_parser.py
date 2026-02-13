"""
Log Parser Service -- Extract and classify dbt test results from log files.

Adapted from spec/dbt-log-parser/dbt_log_parser.py
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

from services.parser_config import (
    DOMAIN_DIRECTORIES,
    DOMAIN_HINTS,
    LAYER_KEYWORDS,
    TEST_TYPE_PREFIXES,
)

logger = logging.getLogger(__name__)


# ===================================================================
# Data classes
# ===================================================================


@dataclass
class TestResult:
    """A single test execution result parsed from the log."""

    test_name: str
    status: str  # PASS | FAIL | WARN | ERROR
    failure_count: Optional[int] = None
    duration_secs: Optional[float] = None
    test_type: str = ""
    data_layer: str = ""
    domain: str = ""
    model_name: str = ""
    sequence_num: Optional[int] = None
    timestamp: str = ""


@dataclass
class ErrorDetail:
    """Expanded detail from the error summary section."""

    test_name: str
    severity: str  # Failure | Warning | Error
    source_file: str = ""
    failure_count: Optional[int] = None
    failure_config: str = ""
    compiled_sql: str = ""
    error_message: str = ""


@dataclass
class RunMetadata:
    """Header-level metadata extracted from the log."""

    log_file: str = ""
    run_timestamp: str = ""
    dbt_target: str = ""
    total_models: int = 0
    total_tests: int = 0
    total_pass: int = 0
    total_fail: int = 0
    total_warn: int = 0
    total_error: int = 0
    total_skip: int = 0
    execution_secs: float = 0.0
    selection_warnings: list[str] = field(default_factory=list)


# ===================================================================
# Regex patterns
# ===================================================================

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m|\[\d+m|\[0m")

# Execution line: "12:48:14  1 of 5522 PASS test_name ... [PASS in 3.82s]"
_EXEC_RE = re.compile(
    r"(\d+:\d+:\d+)\s+"
    r"(\d+)\s+of\s+(\d+)\s+"
    r"(PASS|FAIL\s+\d+|WARN\s+\d+|ERROR)\s+"
    r"(.+?)\s+"
    r"\[.+?\s+in\s+([\d.]+)s\]"
)

# Unit test execution: "5522 of 5522 ERROR model::test_name [ERROR in 0.01s]"
_UNIT_EXEC_RE = re.compile(
    r"(\d+:\d+:\d+)\s+"
    r"(\d+)\s+of\s+(\d+)\s+"
    r"(PASS|ERROR)\s+"
    r"(\S+::\S+)\s+"
    r"\[.+?\s+in\s+([\d.]+)s\]"
)

# Failure detail: "Failure in test test_name (path/to/file.yml)"
_FAILURE_RE = re.compile(
    r"(Failure|Warning)\s+in\s+(test|unit_test)\s+(.+?)\s+\((.+?)\)"
)

# Row count: "Got 164 results, configured to fail if != 0"
_ROW_COUNT_RE = re.compile(
    r"Got\s+(\d+)\s+results?,\s+(configured\s+to\s+.+)"
)

# Compiled SQL: "compiled code at target/compiled/..."
_COMPILED_RE = re.compile(r"compiled\s+code\s+at\s+(.+)")

# Parsing error in unit test
_PARSE_ERROR_RE = re.compile(r"Parsing\s+Error\s+in\s+unit_test\s+(.+)")

# Unit test input not found
_UNIT_INPUT_RE = re.compile(
    r"Unit test '(.+?)' had an input \((.+?)\) which was not found"
)

# Header: "Found 869 models, 5 snapshots, ..."
_HEADER_RE = re.compile(
    r"Found\s+(\d+)\s+models.*?(\d+)\s+data\s+tests"
)

# Concurrency: "Concurrency: 16 threads (target='prod')"
_TARGET_RE = re.compile(r"target='(\w+)'")

# Summary: "Done. PASS=5475 WARN=7 ERROR=44 SKIP=0 NO-OP=0 TOTAL=5526"
_SUMMARY_RE = re.compile(
    r"PASS=(\d+)\s+WARN=(\d+)\s+ERROR=(\d+)\s+SKIP=(\d+).*TOTAL=(\d+)"
)

# Execution time: "0 hours 33 minutes and 0.64 seconds (1980.64s)"
_EXEC_TIME_RE = re.compile(r"\(([\d.]+)s\)\.\s*$")

# Selection criterion warning
_SELECTION_RE = re.compile(
    r"The selection criterion '(.+?)' does not match any enabled nodes"
)

# Timestamp at start of line
_TIMESTAMP_RE = re.compile(r"^(\d+:\d+:\d+)")


# ===================================================================
# LogCleaner
# ===================================================================


class LogCleaner:
    """Strip ANSI escape codes from log lines."""

    @staticmethod
    def clean(text: str) -> str:
        return _ANSI_RE.sub("", text)


# ===================================================================
# TestResultExtractor
# ===================================================================


class TestResultExtractor:
    """Extract test results and error details from cleaned log lines."""

    def __init__(self, lines: list[str]):
        self._lines = lines

    def extract_metadata(self, log_file: str) -> RunMetadata:
        meta = RunMetadata(log_file=log_file)
        for line in self._lines:
            ts_match = _TIMESTAMP_RE.match(line)
            if ts_match and not meta.run_timestamp:
                meta.run_timestamp = ts_match.group(1)

            hdr = _HEADER_RE.search(line)
            if hdr:
                meta.total_models = int(hdr.group(1))
                meta.total_tests = int(hdr.group(2))

            tgt = _TARGET_RE.search(line)
            if tgt:
                meta.dbt_target = tgt.group(1)

            summary = _SUMMARY_RE.search(line)
            if summary:
                meta.total_pass = int(summary.group(1))
                meta.total_warn = int(summary.group(2))
                meta.total_error = int(summary.group(3))
                meta.total_skip = int(summary.group(4))
                meta.total_tests = int(summary.group(5))
                meta.total_fail = meta.total_error

            etime = _EXEC_TIME_RE.search(line)
            if etime:
                meta.execution_secs = float(etime.group(1))

            sel = _SELECTION_RE.search(line)
            if sel:
                meta.selection_warnings.append(sel.group(1))

        return meta

    def extract_results(self) -> list[TestResult]:
        results: list[TestResult] = []
        seen: set[str] = set()

        for line in self._lines:
            # Standard test execution line
            m = _EXEC_RE.search(line)
            if m:
                raw_status = m.group(4).strip()
                status, fail_count = self._parse_status(raw_status)
                name = m.group(5).strip().rstrip(".")
                key = f"{m.group(2)}-{name}"
                if key not in seen:
                    seen.add(key)
                    results.append(
                        TestResult(
                            test_name=name,
                            status=status,
                            failure_count=fail_count,
                            duration_secs=float(m.group(6)),
                            sequence_num=int(m.group(2)),
                            timestamp=m.group(1),
                        )
                    )
                continue

            # Unit test execution line (model::test_name)
            um = _UNIT_EXEC_RE.search(line)
            if um:
                raw_status = um.group(4).strip()
                status, fail_count = self._parse_status(raw_status)
                name = um.group(5).strip()
                key = f"{um.group(2)}-{name}"
                if key not in seen:
                    seen.add(key)
                    results.append(
                        TestResult(
                            test_name=name,
                            status=status,
                            failure_count=fail_count,
                            duration_secs=float(um.group(6)),
                            sequence_num=int(um.group(2)),
                            timestamp=um.group(1),
                        )
                    )

        return results

    def extract_error_details(self) -> list[ErrorDetail]:
        details: list[ErrorDetail] = []
        i = 0
        while i < len(self._lines):
            line = self._lines[i]

            # Failure/Warning in test
            fm = _FAILURE_RE.search(line)
            if fm:
                detail = ErrorDetail(
                    test_name=fm.group(3),
                    severity=fm.group(1),
                    source_file=fm.group(4),
                )
                # Look ahead for row count, compiled sql, error message
                for j in range(i + 1, min(i + 8, len(self._lines))):
                    ahead = self._lines[j]
                    rc = _ROW_COUNT_RE.search(ahead)
                    if rc:
                        detail.failure_count = int(rc.group(1))
                        detail.failure_config = rc.group(2)
                    cs = _COMPILED_RE.search(ahead)
                    if cs:
                        detail.compiled_sql = cs.group(1).strip()
                    pe = _PARSE_ERROR_RE.search(ahead)
                    if pe:
                        detail.error_message = ahead.strip()
                    ui = _UNIT_INPUT_RE.search(ahead)
                    if ui:
                        detail.error_message = ahead.strip()
                details.append(detail)
            i += 1

        return details

    @staticmethod
    def _parse_status(raw: str) -> tuple[str, Optional[int]]:
        parts = raw.split()
        status = parts[0]
        fail_count = int(parts[1]) if len(parts) > 1 else None
        return status, fail_count


# ===================================================================
# TestClassifier
# ===================================================================


class TestClassifier:
    """Classify test results by type, data layer, domain, and model.

    Accepts optional configuration overrides; defaults come from
    ``services.parser_config``.
    """

    def __init__(
        self,
        test_type_prefixes: Optional[list[tuple[str, str]]] = None,
        layer_keywords: Optional[list[str]] = None,
        domain_directories: Optional[list[str]] = None,
        domain_hints: Optional[list[str]] = None,
    ):
        self._test_type_prefixes = (
            test_type_prefixes if test_type_prefixes is not None else TEST_TYPE_PREFIXES
        )
        self._layer_keywords = (
            layer_keywords if layer_keywords is not None else LAYER_KEYWORDS
        )
        self._domain_directories = (
            domain_directories if domain_directories is not None else DOMAIN_DIRECTORIES
        )
        self._domain_hints = (
            domain_hints if domain_hints is not None else DOMAIN_HINTS
        )

    def classify(
        self,
        results: list[TestResult],
        error_details: list[ErrorDetail],
    ) -> None:
        detail_map: dict[str, ErrorDetail] = {
            d.test_name: d for d in error_details
        }
        for r in results:
            r.test_type = self._classify_type(r.test_name)
            source_file = ""
            if r.test_name in detail_map:
                source_file = detail_map[r.test_name].source_file
            r.data_layer = self._classify_layer(r.test_name, source_file)
            r.domain = self._classify_domain(r.test_name, source_file)
            r.model_name = self._extract_model(r.test_name, r.test_type)

    def _classify_type(self, name: str) -> str:
        if "::" in name:
            return "unit_test"
        lower = name.lower()
        for prefix, label in self._test_type_prefixes:
            if lower.startswith(prefix):
                return label
        return "custom"

    def _classify_layer(self, name: str, source_file: str) -> str:
        combined = f"{name} {source_file}".lower()
        for layer in self._layer_keywords:
            # Use word-boundary matching to avoid false positives
            # (e.g. "gold" should not match "goldstein")
            if re.search(rf"(?:^|[_/\\\s]){re.escape(layer)}(?:$|[_/\\\s.])", combined):
                return layer
        return "other"

    def _classify_domain(self, name: str, source_file: str) -> str:
        # Try source file path first (more reliable)
        if source_file:
            parts = source_file.replace("\\", "/").split("/")

            # 1. Check for known domain subdirectories
            for p in parts:
                if p in self._domain_directories:
                    return p

            # 2. Try folder structure: models/<layer>/<domain>/...
            #    Also handles: models/<domain>/<layer>/...
            if "models" in parts:
                idx = parts.index("models")
                # Collect non-leaf path segments after "models/"
                subdirs = [
                    p
                    for p in parts[idx + 1 :]
                    if not p.endswith((".yml", ".sql"))
                ]
                # Filter out layer keywords to isolate domain segments
                layer_set = set(self._layer_keywords)
                domain_candidates = [
                    s for s in subdirs if s.lower() not in layer_set
                ]
                if domain_candidates:
                    return domain_candidates[0]

            # 3. Try any non-root directory that isn't a layer keyword
            #    (handles paths like tests/<domain>/... or schema/<domain>/...)
            layer_set = set(self._layer_keywords)
            skip_dirs = {"models", "tests", "test", "schema", "macros", "target"}
            for p in parts:
                lower_p = p.lower()
                if (
                    lower_p not in layer_set
                    and lower_p not in skip_dirs
                    and not p.endswith((".yml", ".sql"))
                    and p not in (".", "..")
                ):
                    # Only return if it looks like a domain (not a filename)
                    if "." not in p:
                        return p

        # Fall back to test name heuristics -- check known hints
        lower = name.lower()
        for hint in self._domain_hints:
            if hint in lower:
                return hint

        # Dynamic domain extraction from test name:
        # Strip the test type prefix, then extract the model name segment
        # which often encodes the domain (e.g. "not_null_silver_fact_membership__key"
        # -> "silver_fact_membership" -> domain = "membership" after stripping layers).
        remainder = name
        lower_remainder = lower
        for prefix, _ in self._test_type_prefixes:
            if lower_remainder.startswith(prefix + "_"):
                remainder = name[len(prefix) + 1 :]
                lower_remainder = remainder.lower()
                break

        # Remove column suffix after "__"
        if "__" in remainder:
            remainder = remainder.split("__")[0]
            lower_remainder = remainder.lower()

        # Strip leading layer keywords from the remainder
        layer_set = set(self._layer_keywords)
        segments = lower_remainder.split("_")
        while segments and segments[0] in layer_set:
            segments.pop(0)

        if segments:
            # Rejoin as a candidate domain name
            candidate = "_".join(segments)
            if len(candidate) > 2:  # Avoid single-char or empty strings
                return candidate

        return "other"

    def _extract_model(self, name: str, _test_type: str) -> str:
        # Unit tests: "model::test_name" -> model
        if "::" in name:
            return name.split("::")[0]

        # Strip known test type prefixes to get model name
        lower = name.lower()
        remainder = name
        for prefix, _ in self._test_type_prefixes:
            if lower.startswith(prefix + "_"):
                remainder = name[len(prefix) + 1 :]
                break

        # Model name is typically before the column/key suffix
        if "__" in remainder:
            remainder = remainder.split("__")[0]

        return remainder


# ===================================================================
# Main parsing function
# ===================================================================


def parse_log_content(
    filename: str, content: str
) -> tuple[RunMetadata, list[TestResult], list[ErrorDetail]]:
    """
    Parse dbt log content and return structured data.

    Args:
        filename: Name of the log file (for metadata)
        content: Raw content of the log file

    Returns:
        Tuple of (RunMetadata, list of TestResult, list of ErrorDetail)
    """
    logger.info("Starting parse of %s (%d chars)", filename, len(content))

    # Split content into lines and clean
    raw_lines = content.splitlines()
    lines = [LogCleaner.clean(line) for line in raw_lines]

    # Extract data
    extractor = TestResultExtractor(lines)
    metadata = extractor.extract_metadata(filename)
    results = extractor.extract_results()
    error_details = extractor.extract_error_details()

    # Classify results
    classifier = TestClassifier()
    classifier.classify(results, error_details)

    logger.info(
        "Parsed %s: %d results, %d error details",
        filename,
        len(results),
        len(error_details),
    )

    return metadata, results, error_details
