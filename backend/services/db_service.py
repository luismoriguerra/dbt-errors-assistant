"""
Database Service -- Store and retrieve dbt run data from PostgreSQL.
"""

from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from db.tables.dbt_runs import DbtRunsTable
from db.tables.dbt_test_results import DbtTestResultsTable
from db.tables.dbt_error_details import DbtErrorDetailsTable
from services.log_parser import RunMetadata, TestResult, ErrorDetail


def store_run(
    db: Session,
    meta: RunMetadata,
    results: list[TestResult],
    details: list[ErrorDetail],
) -> int:
    """
    Store a parsed dbt run in the database.

    Args:
        db: SQLAlchemy session
        meta: Run metadata
        results: List of test results
        details: List of error details

    Returns:
        The run_id of the inserted run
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

    # Insert test results
    for r in results:
        test_result = DbtTestResultsTable(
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
        db.add(test_result)

    # Insert error details
    for d in details:
        error_detail = DbtErrorDetailsTable(
            run_id=run.run_id,
            test_name=d.test_name,
            severity=d.severity,
            source_file=d.source_file,
            failure_count=d.failure_count,
            failure_config=d.failure_config,
            compiled_sql=d.compiled_sql,
            error_message=d.error_message,
        )
        db.add(error_detail)

    db.commit()
    return run.run_id


def get_runs(db: Session) -> list[dict[str, Any]]:
    """
    Get all runs with summary stats.

    Returns:
        List of run dictionaries
    """
    runs = db.query(DbtRunsTable).order_by(DbtRunsTable.imported_at.desc()).all()
    return [
        {
            "run_id": r.run_id,
            "log_file": r.log_file,
            "run_timestamp": r.run_timestamp,
            "dbt_target": r.dbt_target,
            "total_models": r.total_models,
            "total_tests": r.total_tests,
            "total_pass": r.total_pass,
            "total_fail": r.total_fail,
            "total_warn": r.total_warn,
            "total_error": r.total_error,
            "total_skip": r.total_skip,
            "execution_secs": r.execution_secs,
            "imported_at": r.imported_at.isoformat() if r.imported_at else None,
        }
        for r in runs
    ]


def get_run(db: Session, run_id: int) -> Optional[dict[str, Any]]:
    """
    Get a single run with full summary including breakdowns.

    Returns:
        Run dictionary with by_type, by_layer, by_domain summaries
    """
    run = db.query(DbtRunsTable).filter(DbtRunsTable.run_id == run_id).first()
    if not run:
        return None

    # Get breakdown by test type
    by_type = (
        db.query(
            DbtTestResultsTable.test_type,
            func.count().label("count"),
            func.sum(DbtTestResultsTable.failure_count).label("total_failing_rows"),
        )
        .filter(DbtTestResultsTable.run_id == run_id)
        .filter(DbtTestResultsTable.status.in_(["FAIL", "ERROR"]))
        .group_by(DbtTestResultsTable.test_type)
        .all()
    )

    # Get breakdown by data layer
    by_layer = (
        db.query(
            DbtTestResultsTable.data_layer,
            func.count().label("count"),
            func.sum(DbtTestResultsTable.failure_count).label("total_failing_rows"),
        )
        .filter(DbtTestResultsTable.run_id == run_id)
        .filter(DbtTestResultsTable.status.in_(["FAIL", "ERROR"]))
        .group_by(DbtTestResultsTable.data_layer)
        .all()
    )

    # Get breakdown by domain
    by_domain = (
        db.query(
            DbtTestResultsTable.domain,
            func.count().label("count"),
            func.sum(DbtTestResultsTable.failure_count).label("total_failing_rows"),
        )
        .filter(DbtTestResultsTable.run_id == run_id)
        .filter(DbtTestResultsTable.status.in_(["FAIL", "ERROR"]))
        .group_by(DbtTestResultsTable.domain)
        .all()
    )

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
        "summary": {
            "by_type": [
                {
                    "test_type": row.test_type,
                    "count": row.count,
                    "total_failing_rows": row.total_failing_rows or 0,
                }
                for row in by_type
            ],
            "by_layer": [
                {
                    "data_layer": row.data_layer,
                    "count": row.count,
                    "total_failing_rows": row.total_failing_rows or 0,
                }
                for row in by_layer
            ],
            "by_domain": [
                {
                    "domain": row.domain,
                    "count": row.count,
                    "total_failing_rows": row.total_failing_rows or 0,
                }
                for row in by_domain
            ],
        },
    }


def get_run_errors(
    db: Session,
    run_id: int,
    status: Optional[str] = None,
    test_type: Optional[str] = None,
    data_layer: Optional[str] = None,
    domain: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Get errors for a run with optional filtering.

    Args:
        db: SQLAlchemy session
        run_id: The run ID
        status: Filter by status (FAIL, ERROR, WARN, PASS)
        test_type: Filter by test type
        data_layer: Filter by data layer
        domain: Filter by domain

    Returns:
        List of error dictionaries with joined error details
    """
    query = db.query(DbtTestResultsTable).filter(DbtTestResultsTable.run_id == run_id)

    if status:
        query = query.filter(DbtTestResultsTable.status == status)
    else:
        # Default to showing only failures/errors
        query = query.filter(DbtTestResultsTable.status.in_(["FAIL", "ERROR", "WARN"]))

    if test_type:
        query = query.filter(DbtTestResultsTable.test_type == test_type)
    if data_layer:
        query = query.filter(DbtTestResultsTable.data_layer == data_layer)
    if domain:
        query = query.filter(DbtTestResultsTable.domain == domain)

    results = query.order_by(DbtTestResultsTable.failure_count.desc().nulls_last()).all()

    # Get error details for these tests
    error_details_map = {}
    error_details = (
        db.query(DbtErrorDetailsTable)
        .filter(DbtErrorDetailsTable.run_id == run_id)
        .all()
    )
    for ed in error_details:
        error_details_map[ed.test_name] = {
            "source_file": ed.source_file,
            "failure_config": ed.failure_config,
            "compiled_sql": ed.compiled_sql,
            "error_message": ed.error_message,
        }

    return [
        {
            "result_id": r.result_id,
            "test_name": r.test_name,
            "status": r.status,
            "failure_count": r.failure_count,
            "duration_secs": r.duration_secs,
            "test_type": r.test_type,
            "data_layer": r.data_layer,
            "domain": r.domain,
            "model_name": r.model_name,
            "sequence_num": r.sequence_num,
            "timestamp": r.timestamp,
            "error_detail": error_details_map.get(r.test_name),
        }
        for r in results
    ]
