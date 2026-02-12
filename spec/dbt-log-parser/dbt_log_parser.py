#!/usr/bin/env python3
# Copyright The Linux Foundation and each contributor to LFX.
# SPDX-License-Identifier: MIT
"""
dbt Log Parser -- Extract, classify, and store dbt test results.

Parses dbt build/test log files, categorizes errors by test type, data layer,
and domain, then outputs reports to console, JSON, CSV, or SQLite.
"""

import argparse
import csv
import io
import json
import os
import re
import sqlite3
import sys
from dataclasses import asdict, dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Optional rich import -- fall back to plain text if unavailable
# ---------------------------------------------------------------------------
try:
    from rich.console import Console
    from rich.table import Table

    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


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
    selection_warnings: list = field(default_factory=list)


# ===================================================================
# LogCleaner
# ===================================================================

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m|\[\d+m|\[0m")


class LogCleaner:
    """Strip ANSI escape codes from log lines."""

    @staticmethod
    def clean(text: str) -> str:
        return _ANSI_RE.sub("", text)


# ===================================================================
# TestResultExtractor
# ===================================================================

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

# Unit test START line pattern
_UNIT_START_RE = re.compile(
    r"(\d+:\d+:\d+)\s+"
    r"(\d+)\s+of\s+(\d+)\s+"
    r"START\s+unit_test\s+"
    r"(\S+::\S+)"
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

_TEST_TYPE_PREFIXES = [
    ("dbt_utils_unique_combination_of_columns", "unique_combination"),
    ("dbt_utils_not_empty_string", "not_empty_string"),
    ("dbt_utils_relationships_where", "relationships_where"),
    ("compare_model_counts", "compare_model_counts"),
    ("accepted_values", "accepted_values"),
    ("not_null", "not_null"),
    ("unique", "unique"),
    ("relationships", "relationships"),
]

_LAYER_KEYWORDS = ["bronze", "silver", "gold", "platinum"]


class TestClassifier:
    """Classify test results by type, data layer, domain, and model."""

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

    @staticmethod
    def _classify_type(name: str) -> str:
        if "::" in name:
            return "unit_test"
        lower = name.lower()
        for prefix, label in _TEST_TYPE_PREFIXES:
            if lower.startswith(prefix):
                return label
        # Custom tests (no known prefix)
        return "custom"

    @staticmethod
    def _classify_layer(name: str, source_file: str) -> str:
        combined = f"{name} {source_file}".lower()
        for layer in _LAYER_KEYWORDS:
            if layer in combined:
                return layer
        return "other"

    @staticmethod
    def _classify_domain(name: str, source_file: str) -> str:
        # Try source file path first (more reliable)
        if source_file:
            parts = source_file.replace("\\", "/").split("/")
            # Look for known domain subdirectories
            for p in parts:
                if p in (
                    "organization_dashboard",
                    "individual_dashboard",
                    "reporting",
                    "fact",
                    "dim",
                    "bevy",
                    "census_ti",
                    "stripe",
                    "semantic",
                ):
                    return p
            # Fall back to folder after models/<layer>/
            if "models" in parts:
                idx = parts.index("models")
                if idx + 2 < len(parts):
                    candidate = parts[idx + 2]
                    if not candidate.endswith((".yml", ".sql")):
                        return candidate
                if idx + 1 < len(parts):
                    candidate = parts[idx + 1]
                    if not candidate.endswith((".yml", ".sql")):
                        return candidate

        # Fall back to test name heuristics
        lower = name.lower()
        domain_hints = [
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
        for hint in domain_hints:
            if hint in lower:
                return hint

        return "other"

    @staticmethod
    def _extract_model(name: str, _test_type: str) -> str:
        # Unit tests: "model::test_name" -> model
        if "::" in name:
            return name.split("::")[0]

        # Strip known test type prefixes to get model name
        lower = name.lower()
        remainder = name
        for prefix, _ in _TEST_TYPE_PREFIXES:
            if lower.startswith(prefix + "_"):
                remainder = name[len(prefix) + 1 :]
                break

        # Model name is typically before the column/key suffix
        # e.g. "silver_fact_email_marketing__key" -> "silver_fact_email_marketing"
        if "__" in remainder:
            remainder = remainder.split("__")[0]

        # Truncate at the first column-ish suffix for not_null/unique
        # e.g. "bronze_census_ti_purchases_purchase_date" ->
        #       hard to split reliably, keep as-is
        return remainder


# ===================================================================
# SqliteStore
# ===================================================================

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS runs (
    run_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    log_file       TEXT NOT NULL,
    run_timestamp  TEXT,
    dbt_target     TEXT,
    total_models   INTEGER,
    total_tests    INTEGER,
    total_pass     INTEGER,
    total_fail     INTEGER,
    total_warn     INTEGER,
    total_error    INTEGER,
    total_skip     INTEGER,
    execution_secs REAL,
    imported_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS test_results (
    result_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id         INTEGER NOT NULL REFERENCES runs(run_id),
    test_name      TEXT NOT NULL,
    status         TEXT NOT NULL,
    failure_count  INTEGER,
    duration_secs  REAL,
    test_type      TEXT,
    data_layer     TEXT,
    domain         TEXT,
    model_name     TEXT,
    sequence_num   INTEGER,
    timestamp      TEXT
);

CREATE TABLE IF NOT EXISTS error_details (
    detail_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id         INTEGER NOT NULL REFERENCES runs(run_id),
    test_name      TEXT NOT NULL,
    severity       TEXT NOT NULL,
    source_file    TEXT,
    failure_count  INTEGER,
    failure_config TEXT,
    compiled_sql   TEXT,
    error_message  TEXT
);

CREATE INDEX IF NOT EXISTS idx_test_results_run
    ON test_results(run_id);
CREATE INDEX IF NOT EXISTS idx_test_results_status
    ON test_results(status);
CREATE INDEX IF NOT EXISTS idx_test_results_type
    ON test_results(test_type);
CREATE INDEX IF NOT EXISTS idx_test_results_layer
    ON test_results(data_layer);
CREATE INDEX IF NOT EXISTS idx_test_results_domain
    ON test_results(domain);
CREATE INDEX IF NOT EXISTS idx_error_details_run
    ON error_details(run_id);
"""

BUILT_IN_QUERIES: dict[str, tuple[str, str]] = {
    "summary": (
        "Run summary for all imported runs",
        """
        SELECT run_id, log_file, run_timestamp, total_pass, total_fail,
               total_warn, total_error, total_tests,
               ROUND(total_fail * 100.0 / NULLIF(total_tests, 0), 1)
                   AS fail_pct,
               execution_secs
        FROM runs ORDER BY imported_at DESC;
        """,
    ),
    "errors-by-type": (
        "Error counts grouped by test type (latest run)",
        """
        SELECT test_type, COUNT(*) AS test_count,
               SUM(failure_count) AS total_failing_rows,
               GROUP_CONCAT(DISTINCT model_name) AS affected_models
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
          AND status IN ('FAIL','ERROR')
        GROUP BY test_type ORDER BY test_count DESC;
        """,
    ),
    "errors-by-layer": (
        "Error counts grouped by data layer (latest run)",
        """
        SELECT data_layer, COUNT(*) AS fail_count,
               SUM(failure_count) AS total_failing_rows
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
          AND status IN ('FAIL','ERROR')
        GROUP BY data_layer ORDER BY fail_count DESC;
        """,
    ),
    "errors-by-domain": (
        "Error counts grouped by domain area (latest run)",
        """
        SELECT domain, COUNT(*) AS fail_count,
               SUM(failure_count) AS total_failing_rows,
               GROUP_CONCAT(DISTINCT test_type) AS test_types
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
          AND status IN ('FAIL','ERROR')
        GROUP BY domain ORDER BY fail_count DESC;
        """,
    ),
    "top-failures": (
        "Tests with the most failing rows (latest run, top 20)",
        """
        SELECT test_name, status, failure_count, test_type,
               data_layer, domain, duration_secs
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
          AND status IN ('FAIL','ERROR')
        ORDER BY failure_count DESC LIMIT 20;
        """,
    ),
    "all-errors": (
        "Full detailed list of every failing test (latest run)",
        """
        SELECT tr.test_name, tr.status, tr.failure_count, tr.test_type,
               tr.data_layer, tr.domain, tr.duration_secs,
               ed.source_file, ed.compiled_sql
        FROM test_results tr
        LEFT JOIN error_details ed
            ON tr.run_id = ed.run_id AND tr.test_name = ed.test_name
        WHERE tr.run_id = (SELECT MAX(run_id) FROM runs)
          AND tr.status IN ('FAIL','ERROR')
        ORDER BY tr.failure_count DESC;
        """,
    ),
    "warnings": (
        "All warnings from latest run",
        """
        SELECT tr.test_name, tr.failure_count, tr.test_type, tr.data_layer,
               ed.source_file
        FROM test_results tr
        LEFT JOIN error_details ed
            ON tr.run_id = ed.run_id AND tr.test_name = ed.test_name
        WHERE tr.run_id = (SELECT MAX(run_id) FROM runs)
          AND tr.status = 'WARN'
        ORDER BY tr.failure_count DESC;
        """,
    ),
    "new-errors": (
        "Errors in latest run NOT present in previous run",
        """
        SELECT tr.test_name, tr.failure_count, tr.test_type,
               tr.data_layer, tr.domain
        FROM test_results tr
        WHERE tr.run_id = (SELECT MAX(run_id) FROM runs)
          AND tr.status IN ('FAIL','ERROR')
          AND tr.test_name NOT IN (
              SELECT test_name FROM test_results
              WHERE run_id = (
                  SELECT MAX(run_id) FROM runs
                  WHERE run_id < (SELECT MAX(run_id) FROM runs)
              )
              AND status IN ('FAIL','ERROR')
          )
        ORDER BY tr.failure_count DESC;
        """,
    ),
    "resolved": (
        "Errors from previous run that now pass",
        """
        SELECT prev.test_name, prev.failure_count AS prev_failures,
               curr.status AS current_status, prev.test_type, prev.data_layer
        FROM test_results prev
        JOIN test_results curr
            ON prev.test_name = curr.test_name
            AND curr.run_id = (SELECT MAX(run_id) FROM runs)
        WHERE prev.run_id = (
                  SELECT MAX(run_id) FROM runs
                  WHERE run_id < (SELECT MAX(run_id) FROM runs)
              )
          AND prev.status IN ('FAIL','ERROR')
          AND curr.status = 'PASS';
        """,
    ),
    "trend": (
        "Error count trend across all runs",
        """
        SELECT r.run_id, r.log_file, r.run_timestamp,
               r.total_fail, r.total_warn, r.total_error,
               r.total_fail - LAG(r.total_fail) OVER (ORDER BY r.run_id)
                   AS fail_delta
        FROM runs r ORDER BY r.run_id;
        """,
    ),
    "worsening": (
        "Tests whose failure count increased vs previous run",
        """
        SELECT curr.test_name,
               prev.failure_count AS prev_count,
               curr.failure_count AS curr_count,
               curr.failure_count - prev.failure_count AS delta,
               curr.test_type, curr.data_layer
        FROM test_results curr
        JOIN test_results prev
            ON curr.test_name = prev.test_name
            AND prev.run_id = (
                SELECT MAX(run_id) FROM runs
                WHERE run_id < (SELECT MAX(run_id) FROM runs)
            )
        WHERE curr.run_id = (SELECT MAX(run_id) FROM runs)
          AND curr.status IN ('FAIL','ERROR')
          AND prev.status IN ('FAIL','ERROR')
          AND curr.failure_count > prev.failure_count
        ORDER BY delta DESC;
        """,
    ),
    "model-health": (
        "Pass rate per model (models with failures only, latest run)",
        """
        SELECT model_name,
               COUNT(*) AS total_tests,
               SUM(CASE WHEN status = 'PASS' THEN 1 ELSE 0 END) AS passing,
               SUM(CASE WHEN status IN ('FAIL','ERROR') THEN 1 ELSE 0 END)
                   AS failing,
               ROUND(
                   SUM(CASE WHEN status = 'PASS' THEN 1 ELSE 0 END)
                   * 100.0 / COUNT(*), 1
               ) AS pass_rate
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
        GROUP BY model_name
        HAVING failing > 0
        ORDER BY pass_rate ASC;
        """,
    ),
    "slowest-tests": (
        "Longest-running tests (latest run, top 20)",
        """
        SELECT test_name, status, duration_secs, test_type, data_layer
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
        ORDER BY duration_secs DESC LIMIT 20;
        """,
    ),
    "layer-summary": (
        "Pass/fail/warn/error breakdown per data layer (latest run)",
        """
        SELECT data_layer,
               SUM(CASE WHEN status = 'PASS' THEN 1 ELSE 0 END) AS pass,
               SUM(CASE WHEN status = 'FAIL' THEN 1 ELSE 0 END) AS fail,
               SUM(CASE WHEN status = 'WARN' THEN 1 ELSE 0 END) AS warn,
               SUM(CASE WHEN status = 'ERROR' THEN 1 ELSE 0 END) AS error,
               ROUND(
                   SUM(CASE WHEN status = 'PASS' THEN 1 ELSE 0 END)
                   * 100.0 / COUNT(*), 1
               ) AS pass_rate
        FROM test_results
        WHERE run_id = (SELECT MAX(run_id) FROM runs)
        GROUP BY data_layer ORDER BY fail DESC;
        """,
    ),
}


class SqliteStore:
    """Manage SQLite storage for parsed dbt test results."""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._conn = sqlite3.connect(db_path)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._create_schema()

    def _create_schema(self) -> None:
        self._conn.executescript(_SCHEMA_SQL)

    def insert_run(
        self,
        meta: RunMetadata,
        results: list[TestResult],
        details: list[ErrorDetail],
    ) -> int:
        cur = self._conn.cursor()
        cur.execute(
            """
            INSERT INTO runs (
                log_file, run_timestamp, dbt_target, total_models,
                total_tests, total_pass, total_fail, total_warn,
                total_error, total_skip, execution_secs
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                meta.log_file,
                meta.run_timestamp,
                meta.dbt_target,
                meta.total_models,
                meta.total_tests,
                meta.total_pass,
                meta.total_fail,
                meta.total_warn,
                meta.total_error,
                meta.total_skip,
                meta.execution_secs,
            ),
        )
        run_id = cur.lastrowid

        for r in results:
            cur.execute(
                """
                INSERT INTO test_results (
                    run_id, test_name, status, failure_count, duration_secs,
                    test_type, data_layer, domain, model_name,
                    sequence_num, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    r.test_name,
                    r.status,
                    r.failure_count,
                    r.duration_secs,
                    r.test_type,
                    r.data_layer,
                    r.domain,
                    r.model_name,
                    r.sequence_num,
                    r.timestamp,
                ),
            )

        for d in details:
            cur.execute(
                """
                INSERT INTO error_details (
                    run_id, test_name, severity, source_file,
                    failure_count, failure_config, compiled_sql,
                    error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    d.test_name,
                    d.severity,
                    d.source_file,
                    d.failure_count,
                    d.failure_config,
                    d.compiled_sql,
                    d.error_message,
                ),
            )

        self._conn.commit()
        return run_id

    def run_query(self, sql: str) -> tuple[list[str], list[tuple]]:
        cur = self._conn.cursor()
        cur.execute(sql)
        columns = [desc[0] for desc in cur.description] if cur.description else []
        rows = cur.fetchall()
        return columns, rows

    def run_named_query(self, name: str) -> tuple[list[str], list[tuple], str]:
        if name not in BUILT_IN_QUERIES:
            available = ", ".join(sorted(BUILT_IN_QUERIES.keys()))
            raise ValueError(
                f"Unknown query '{name}'. Available: {available}"
            )
        description, sql = BUILT_IN_QUERIES[name]
        columns, rows = self.run_query(sql)
        return columns, rows, description

    def close(self) -> None:
        self._conn.close()


# ===================================================================
# ReportGenerator
# ===================================================================


class ReportGenerator:
    """Generate console, JSON, and CSV reports from parsed results."""

    def __init__(
        self,
        meta: RunMetadata,
        results: list[TestResult],
        details: list[ErrorDetail],
    ):
        self._meta = meta
        self._results = results
        self._details = details
        self._failures = [
            r for r in results if r.status in ("FAIL", "ERROR")
        ]
        self._warnings = [r for r in results if r.status == "WARN"]

    # ---- Console output (rich or plain) ----

    def print_console(self) -> None:
        if RICH_AVAILABLE:
            self._print_rich()
        else:
            self._print_plain()

    def _print_rich(self) -> None:
        console = Console()
        self._rich_summary(console)
        if self._failures:
            self._rich_errors_by_type(console)
            self._rich_errors_by_layer(console)
            self._rich_errors_by_domain(console)
            self._rich_top_failures(console)
            self._rich_detailed_errors(console)
        if self._warnings:
            self._rich_warnings(console)
        if not self._failures and not self._warnings:
            console.print("\n[bold green]All tests passed![/bold green]\n")

    def _rich_summary(self, console: Console) -> None:
        console.print("\n[bold]== dbt Test Run Summary ==[/bold]")
        console.print(f"  Log file:    {self._meta.log_file}")
        console.print(f"  Target:      {self._meta.dbt_target}")
        console.print(f"  Models:      {self._meta.total_models}")
        console.print(f"  Duration:    {self._meta.execution_secs:.1f}s")
        console.print(
            f"  Results:     "
            f"[green]PASS={self._meta.total_pass}[/green]  "
            f"[red]FAIL={self._meta.total_fail}[/red]  "
            f"[yellow]WARN={self._meta.total_warn}[/yellow]  "
            f"[red]ERROR={self._meta.total_error}[/red]  "
            f"SKIP={self._meta.total_skip}  "
            f"TOTAL={self._meta.total_tests}"
        )
        if self._meta.selection_warnings:
            console.print(
                f"  Selection warnings: "
                f"{', '.join(self._meta.selection_warnings)}"
            )
        console.print()

    def _rich_errors_by_type(self, console: Console) -> None:
        groups: dict[str, list[TestResult]] = {}
        for r in self._failures:
            groups.setdefault(r.test_type, []).append(r)

        table = Table(title="Errors by Test Type")
        table.add_column("Test Type", style="bold")
        table.add_column("Count", justify="right")
        table.add_column("Total Failing Rows", justify="right")
        for ttype in sorted(groups, key=lambda k: -len(groups[k])):
            items = groups[ttype]
            total_rows = sum(r.failure_count or 0 for r in items)
            table.add_row(ttype, str(len(items)), f"{total_rows:,}")
        console.print(table)
        console.print()

    def _rich_errors_by_layer(self, console: Console) -> None:
        groups: dict[str, list[TestResult]] = {}
        for r in self._failures:
            groups.setdefault(r.data_layer, []).append(r)

        table = Table(title="Errors by Data Layer")
        table.add_column("Layer", style="bold")
        table.add_column("Count", justify="right")
        table.add_column("Total Failing Rows", justify="right")
        for layer in sorted(groups, key=lambda k: -len(groups[k])):
            items = groups[layer]
            total_rows = sum(r.failure_count or 0 for r in items)
            table.add_row(layer, str(len(items)), f"{total_rows:,}")
        console.print(table)
        console.print()

    def _rich_errors_by_domain(self, console: Console) -> None:
        groups: dict[str, list[TestResult]] = {}
        for r in self._failures:
            groups.setdefault(r.domain, []).append(r)

        table = Table(title="Errors by Domain")
        table.add_column("Domain", style="bold")
        table.add_column("Count", justify="right")
        table.add_column("Total Failing Rows", justify="right")
        table.add_column("Test Types")
        for domain in sorted(groups, key=lambda k: -len(groups[k])):
            items = groups[domain]
            total_rows = sum(r.failure_count or 0 for r in items)
            types = ", ".join(sorted({r.test_type for r in items}))
            table.add_row(
                domain, str(len(items)), f"{total_rows:,}", types
            )
        console.print(table)
        console.print()

    def _rich_top_failures(self, console: Console) -> None:
        top = sorted(
            self._failures,
            key=lambda r: r.failure_count or 0,
            reverse=True,
        )[:20]
        table = Table(title="Top Failures by Row Count")
        table.add_column("Test Name")
        table.add_column("Failing Rows", justify="right", style="red")
        table.add_column("Type")
        table.add_column("Layer")
        table.add_column("Duration", justify="right")
        for r in top:
            table.add_row(
                self._truncate(r.test_name, 70),
                f"{r.failure_count or 0:,}",
                r.test_type,
                r.data_layer,
                f"{r.duration_secs:.1f}s" if r.duration_secs else "",
            )
        console.print(table)
        console.print()

    def _rich_detailed_errors(self, console: Console) -> None:
        detail_map = {d.test_name: d for d in self._details}
        table = Table(title="All Failing Tests (detailed)")
        table.add_column("Test Name")
        table.add_column("Status", style="red")
        table.add_column("Rows", justify="right")
        table.add_column("Type")
        table.add_column("Layer")
        table.add_column("Domain")
        table.add_column("Source File")
        for r in sorted(
            self._failures,
            key=lambda x: x.failure_count or 0,
            reverse=True,
        ):
            d = detail_map.get(r.test_name)
            table.add_row(
                self._truncate(r.test_name, 60),
                r.status,
                f"{r.failure_count or 0:,}",
                r.test_type,
                r.data_layer,
                r.domain,
                self._truncate(d.source_file if d else "", 50),
            )
        console.print(table)
        console.print()

    def _rich_warnings(self, console: Console) -> None:
        detail_map = {d.test_name: d for d in self._details}
        table = Table(title="Warnings")
        table.add_column("Test Name")
        table.add_column("Rows", justify="right", style="yellow")
        table.add_column("Type")
        table.add_column("Layer")
        table.add_column("Source File")
        for r in sorted(
            self._warnings,
            key=lambda x: x.failure_count or 0,
            reverse=True,
        ):
            d = detail_map.get(r.test_name)
            table.add_row(
                self._truncate(r.test_name, 60),
                f"{r.failure_count or 0:,}",
                r.test_type,
                r.data_layer,
                self._truncate(d.source_file if d else "", 50),
            )
        console.print(table)
        console.print()

    def _print_plain(self) -> None:
        m = self._meta
        print("\n== dbt Test Run Summary ==")
        print(f"  Log file:    {m.log_file}")
        print(f"  Target:      {m.dbt_target}")
        print(f"  Models:      {m.total_models}")
        print(f"  Duration:    {m.execution_secs:.1f}s")
        print(
            f"  Results:     PASS={m.total_pass}  FAIL={m.total_fail}  "
            f"WARN={m.total_warn}  ERROR={m.total_error}  "
            f"SKIP={m.total_skip}  TOTAL={m.total_tests}"
        )
        if m.selection_warnings:
            print(f"  Selection warnings: {', '.join(m.selection_warnings)}")

        if self._failures:
            print(f"\n-- Failing Tests ({len(self._failures)}) --")
            for r in sorted(
                self._failures,
                key=lambda x: x.failure_count or 0,
                reverse=True,
            ):
                print(
                    f"  [{r.status}] {r.test_name}  "
                    f"rows={r.failure_count or 0}  "
                    f"type={r.test_type}  layer={r.data_layer}  "
                    f"domain={r.domain}"
                )

        if self._warnings:
            print(f"\n-- Warnings ({len(self._warnings)}) --")
            for r in sorted(
                self._warnings,
                key=lambda x: x.failure_count or 0,
                reverse=True,
            ):
                print(
                    f"  [WARN] {r.test_name}  "
                    f"rows={r.failure_count or 0}  "
                    f"type={r.test_type}  layer={r.data_layer}"
                )

        if not self._failures and not self._warnings:
            print("\nAll tests passed!")
        print()

    # ---- JSON output ----

    def to_json(self) -> str:
        data = {
            "run": asdict(self._meta),
            "failures": [asdict(r) for r in self._failures],
            "warnings": [asdict(r) for r in self._warnings],
            "error_details": [asdict(d) for d in self._details],
            "summary": {
                "by_type": self._group_by("test_type"),
                "by_layer": self._group_by("data_layer"),
                "by_domain": self._group_by("domain"),
            },
        }
        return json.dumps(data, indent=2, default=str)

    # ---- CSV output ----

    def to_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "test_name",
                "status",
                "failure_count",
                "duration_secs",
                "test_type",
                "data_layer",
                "domain",
                "model_name",
            ]
        )
        for r in self._failures + self._warnings:
            writer.writerow(
                [
                    r.test_name,
                    r.status,
                    r.failure_count,
                    r.duration_secs,
                    r.test_type,
                    r.data_layer,
                    r.domain,
                    r.model_name,
                ]
            )
        return buf.getvalue()

    # ---- Helpers ----

    def _group_by(self, attr: str) -> dict:
        groups: dict[str, dict] = {}
        for r in self._failures:
            key = getattr(r, attr)
            if key not in groups:
                groups[key] = {"count": 0, "total_failing_rows": 0}
            groups[key]["count"] += 1
            groups[key]["total_failing_rows"] += r.failure_count or 0
        return groups

    @staticmethod
    def _truncate(text: str, max_len: int) -> str:
        if len(text) <= max_len:
            return text
        return text[: max_len - 3] + "..."


# ===================================================================
# DbtLogParser (orchestrator)
# ===================================================================


class DbtLogParser:
    """Top-level orchestrator: read file, parse, classify, output."""

    def __init__(self, log_path: str):
        self._log_path = log_path
        self._lines: list[str] = []
        self._meta: Optional[RunMetadata] = None
        self._results: list[TestResult] = []
        self._details: list[ErrorDetail] = []

    def parse(self) -> None:
        raw = self._read_file()
        self._lines = [LogCleaner.clean(line) for line in raw]

        extractor = TestResultExtractor(self._lines)
        self._meta = extractor.extract_metadata(self._log_path)
        self._results = extractor.extract_results()
        self._details = extractor.extract_error_details()

        classifier = TestClassifier()
        classifier.classify(self._results, self._details)

    @property
    def metadata(self) -> RunMetadata:
        return self._meta

    @property
    def results(self) -> list[TestResult]:
        return self._results

    @property
    def details(self) -> list[ErrorDetail]:
        return self._details

    def report(self) -> ReportGenerator:
        return ReportGenerator(self._meta, self._results, self._details)

    def _read_file(self) -> list[str]:
        with open(self._log_path, encoding="utf-8", errors="replace") as f:
            return f.readlines()


# ===================================================================
# CLI helpers
# ===================================================================


def print_query_result(
    columns: list[str], rows: list[tuple], title: str = ""
) -> None:
    """Print SQL query results to console."""
    if RICH_AVAILABLE:
        console = Console()
        table = Table(title=title or "Query Results")
        for col in columns:
            table.add_column(col)
        for row in rows:
            table.add_row(*[str(v) if v is not None else "" for v in row])
        console.print(table)
        console.print(f"  ({len(rows)} rows)\n")
    else:
        if title:
            print(f"\n{title}")
        if columns:
            print("  " + " | ".join(columns))
            print("  " + "-+-".join("-" * len(c) for c in columns))
        for row in rows:
            print(
                "  "
                + " | ".join(str(v) if v is not None else "" for v in row)
            )
        print(f"  ({len(rows)} rows)\n")


def list_queries() -> None:
    """Print all available built-in queries."""
    if RICH_AVAILABLE:
        console = Console()
        table = Table(title="Built-in Queries")
        table.add_column("Name", style="bold")
        table.add_column("Description")
        for name in sorted(BUILT_IN_QUERIES):
            desc, _ = BUILT_IN_QUERIES[name]
            table.add_row(name, desc)
        console.print(table)
    else:
        print("\nBuilt-in Queries:")
        for name in sorted(BUILT_IN_QUERIES):
            desc, _ = BUILT_IN_QUERIES[name]
            print(f"  {name:<20s} {desc}")
    print()


# ===================================================================
# Main entry point
# ===================================================================


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dbt_log_parser",
        description=(
            "Parse dbt build/test log files, categorize errors by type, "
            "data layer, and domain. Output reports to console, JSON, "
            "CSV, or SQLite."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  %(prog)s console_output.log\n"
            "  %(prog)s console_output.log --json -o report.json\n"
            "  %(prog)s console_output.log --csv -o report.csv\n"
            "  %(prog)s console_output.log --db dbt_tests.db\n"
            "  %(prog)s --db dbt_tests.db --query errors-by-type\n"
            "  %(prog)s --db dbt_tests.db --sql "
            '"SELECT * FROM test_results WHERE status=\'FAIL\'"\n'
            "  %(prog)s --db dbt_tests.db --list-queries\n"
        ),
    )
    parser.add_argument(
        "log_file",
        nargs="?",
        help="Path to dbt log file to parse",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="Output failing/warning tests as CSV",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Write output to file instead of stdout",
    )
    parser.add_argument(
        "--db",
        help="SQLite database path (imports log and/or runs queries)",
    )
    parser.add_argument(
        "--query",
        help="Run a built-in query against the SQLite database",
    )
    parser.add_argument(
        "--sql",
        help="Run raw SQL against the SQLite database",
    )
    parser.add_argument(
        "--list-queries",
        action="store_true",
        help="List all available built-in queries",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # List queries mode
    if args.list_queries:
        list_queries()
        return

    # Query-only mode (no log file needed)
    if args.db and (args.query or args.sql) and not args.log_file:
        if not os.path.exists(args.db):
            print(f"Error: database '{args.db}' not found.", file=sys.stderr)
            sys.exit(1)
        store = SqliteStore(args.db)
        try:
            if args.query:
                columns, rows, desc = store.run_named_query(args.query)
                print_query_result(columns, rows, title=desc)
            elif args.sql:
                columns, rows = store.run_query(args.sql)
                print_query_result(columns, rows)
        except (ValueError, sqlite3.Error) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        finally:
            store.close()
        return

    # Log file is required for parsing
    if not args.log_file:
        parser.print_help()
        sys.exit(1)

    if not os.path.exists(args.log_file):
        print(
            f"Error: log file '{args.log_file}' not found.", file=sys.stderr
        )
        sys.exit(1)

    # Parse the log
    log_parser = DbtLogParser(args.log_file)
    log_parser.parse()
    report = log_parser.report()

    # Store in SQLite if requested
    if args.db:
        store = SqliteStore(args.db)
        run_id = store.insert_run(
            log_parser.metadata, log_parser.results, log_parser.details
        )
        print(f"Imported into '{args.db}' as run_id={run_id}")

        # Also run a query if specified alongside import
        if args.query:
            columns, rows, desc = store.run_named_query(args.query)
            print_query_result(columns, rows, title=desc)
        elif args.sql:
            columns, rows = store.run_query(args.sql)
            print_query_result(columns, rows)

        store.close()

    # Output format
    output_text = None
    if args.json:
        output_text = report.to_json()
    elif args.csv:
        output_text = report.to_csv()

    if output_text is not None:
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(output_text)
            print(f"Output written to '{args.output}'")
        else:
            print(output_text)
    elif not args.db or (not args.query and not args.sql):
        # Print console report if no export format and not query-only mode
        report.print_console()


if __name__ == "__main__":
    main()
