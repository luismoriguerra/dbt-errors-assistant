"""
Database Service -- Store and retrieve dbt run data from PostgreSQL.
"""

import logging
from typing import Any, Optional

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from db.tables.dbt_runs import DbtRunsTable
from db.tables.dbt_test_results import DbtTestResultsTable
from db.tables.dbt_error_details import DbtErrorDetailsTable
from services.log_parser import RunMetadata, TestResult, ErrorDetail


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run_to_dict(run: DbtRunsTable) -> dict[str, Any]:
    """Serialize a DbtRunsTable row to a plain dict."""
    return {
        "run_id": run.run_id,
        "log_file": run.log_file,
        "run_timestamp": run.run_timestamp,
        "dbt_target": run.dbt_target,
        "total_models": run.total_models,
        "total_tests": run.total_tests,
        "total_pass": run.total_pass,
        "total_fail": run.total_fail,
        "total_warn": run.total_warn,
        "total_error": run.total_error,
        "total_skip": run.total_skip,
        "execution_secs": run.execution_secs,
        "imported_at": run.imported_at.isoformat() if run.imported_at else None,
    }


def _get_failure_breakdown(
    db: Session, run_id: int, column: Any
) -> list[dict[str, Any]]:
    """Get a count + total_failing_rows breakdown grouped by *column*."""
    rows = (
        db.query(
            column,
            func.count().label("count"),
            func.sum(DbtTestResultsTable.failure_count).label("total_failing_rows"),
        )
        .filter(DbtTestResultsTable.run_id == run_id)
        .filter(DbtTestResultsTable.status.in_(["FAIL", "ERROR"]))
        .group_by(column)
        .all()
    )
    return [
        {
            "label": row[0],
            "count": row[1],
            "total_failing_rows": row[2] or 0,
        }
        for row in rows
    ]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_exists(db: Session, run_id: int) -> bool:
    """Lightweight check whether a run exists."""
    return (
        db.query(DbtRunsTable.run_id)
        .filter(DbtRunsTable.run_id == run_id)
        .first()
        is not None
    )


def store_run(
    db: Session,
    meta: RunMetadata,
    results: list[TestResult],
    details: list[ErrorDetail],
) -> int:
    """
    Store a parsed dbt run in the database.

    Returns:
        The run_id of the inserted run.
    """
    # Insert run metadata
    run = DbtRunsTable(
        log_file=meta.log_file,
        run_timestamp=meta.run_timestamp,
        dbt_target=meta.dbt_target,
        total_models=meta.total_models,
        total_tests=meta.total_tests,
        total_pass=meta.total_pass,
        total_fail=meta.total_fail,
        total_warn=meta.total_warn,
        total_error=meta.total_error,
        total_skip=meta.total_skip,
        execution_secs=meta.execution_secs,
    )
    db.add(run)
    db.flush()  # Get the run_id

    # Bulk-insert test results
    test_result_objects = [
        DbtTestResultsTable(
            run_id=run.run_id,
            test_name=r.test_name,
            status=r.status,
            failure_count=r.failure_count,
            duration_secs=r.duration_secs,
            test_type=r.test_type,
            data_layer=r.data_layer,
            domain=r.domain,
            model_name=r.model_name,
            sequence_num=r.sequence_num,
            timestamp=r.timestamp,
        )
        for r in results
    ]
    db.add_all(test_result_objects)

    # Bulk-insert error details
    error_detail_objects = [
        DbtErrorDetailsTable(
            run_id=run.run_id,
            test_name=d.test_name,
            severity=d.severity,
            source_file=d.source_file,
            failure_count=d.failure_count,
            failure_config=d.failure_config,
            compiled_sql=d.compiled_sql,
            error_message=d.error_message,
        )
        for d in details
    ]
    db.add_all(error_detail_objects)

    db.commit()
    logger.info(
        "Stored run %d: %d test results, %d error details",
        run.run_id,
        len(test_result_objects),
        len(error_detail_objects),
    )
    return run.run_id


def get_runs(
    db: Session, skip: int = 0, limit: int = 50
) -> list[dict[str, Any]]:
    """Get all runs with summary stats (paginated)."""
    runs = (
        db.query(DbtRunsTable)
        .order_by(DbtRunsTable.imported_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_run_to_dict(r) for r in runs]


def get_runs_total(db: Session) -> int:
    """Return total number of runs."""
    return db.query(func.count(DbtRunsTable.run_id)).scalar() or 0


def get_run(db: Session, run_id: int) -> Optional[dict[str, Any]]:
    """Get a single run with full summary including breakdowns."""
    run = db.query(DbtRunsTable).filter(DbtRunsTable.run_id == run_id).first()
    if not run:
        return None

    result = _run_to_dict(run)
    result["summary"] = {
        "by_type": _get_failure_breakdown(
            db, run_id, DbtTestResultsTable.test_type
        ),
        "by_layer": _get_failure_breakdown(
            db, run_id, DbtTestResultsTable.data_layer
        ),
        "by_domain": _get_failure_breakdown(
            db, run_id, DbtTestResultsTable.domain
        ),
    }
    return result


def get_run_errors(
    db: Session,
    run_id: int,
    status: Optional[str] = None,
    test_type: Optional[str] = None,
    data_layer: Optional[str] = None,
    domain: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """
    Get errors for a run with optional filtering using a SQL JOIN.

    Returns:
        List of error dicts with joined error details (paginated).
    """
    query = (
        db.query(DbtTestResultsTable, DbtErrorDetailsTable)
        .outerjoin(
            DbtErrorDetailsTable,
            and_(
                DbtTestResultsTable.run_id == DbtErrorDetailsTable.run_id,
                DbtTestResultsTable.test_name == DbtErrorDetailsTable.test_name,
            ),
        )
        .filter(DbtTestResultsTable.run_id == run_id)
    )

    if status:
        query = query.filter(DbtTestResultsTable.status == status)
    else:
        # Default to showing only failures/errors/warnings
        query = query.filter(
            DbtTestResultsTable.status.in_(["FAIL", "ERROR", "WARN"])
        )

    if test_type:
        query = query.filter(DbtTestResultsTable.test_type == test_type)
    if data_layer:
        query = query.filter(DbtTestResultsTable.data_layer == data_layer)
    if domain:
        query = query.filter(DbtTestResultsTable.domain == domain)

    rows = (
        query.order_by(DbtTestResultsTable.failure_count.desc().nulls_last())
        .offset(skip)
        .limit(limit)
        .all()
    )

    results: list[dict[str, Any]] = []
    for test_result, error_detail in rows:
        item: dict[str, Any] = {
            "result_id": test_result.result_id,
            "test_name": test_result.test_name,
            "status": test_result.status,
            "failure_count": test_result.failure_count,
            "duration_secs": test_result.duration_secs,
            "test_type": test_result.test_type,
            "data_layer": test_result.data_layer,
            "domain": test_result.domain,
            "model_name": test_result.model_name,
            "sequence_num": test_result.sequence_num,
            "timestamp": test_result.timestamp,
            "error_detail": None,
        }
        if error_detail is not None:
            item["error_detail"] = {
                "source_file": error_detail.source_file,
                "failure_config": error_detail.failure_config,
                "compiled_sql": error_detail.compiled_sql,
                "error_message": error_detail.error_message,
            }
        results.append(item)

    return results
