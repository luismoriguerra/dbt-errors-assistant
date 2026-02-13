"""
Custom API routes for the DBT Debug Agent.
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from api.schemas import (
    ErrorListResponse,
    PaginatedSessionsResponse,
    RunDetailResponse,
    RunListResponse,
    SessionReportMapRequest,
    UploadResponse,
)
from config import MAX_UPLOAD_BYTES
from db.session import get_db
from services.db_service import (
    get_run,
    get_run_errors,
    get_runs,
    get_runs_total,
    run_exists,
    store_run,
)
from services.log_parser import parse_log_content
from services.session_service import (
    create_session_report_mapping,
    get_session_runs,
    get_sessions_for_report,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["dbt"])


@router.post("/upload-logs", response_model=UploadResponse)
async def upload_logs(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload a dbt log file, parse it, and store the results.

    Accepts .log, .txt, or .json files containing dbt console output.
    """
    # Validate file type
    if file.filename and not file.filename.endswith((".log", ".txt", ".json")):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Please upload a .log, .txt, or .json file.",
        )

    # Read file content
    content = await file.read()

    # Validate file size
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size is {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    try:
        content_str = content.decode("utf-8")
    except UnicodeDecodeError:
        content_str = content.decode("utf-8", errors="replace")

    # Parse the log content
    filename = file.filename or "uploaded_log"
    logger.info("Parsing uploaded log file: %s (%d bytes)", filename, len(content))

    try:
        metadata, results, error_details = parse_log_content(filename, content_str)
    except Exception as exc:
        logger.error("Failed to parse log file %s: %s", filename, exc)
        raise HTTPException(
            status_code=422,
            detail=f"Failed to parse log file: {exc}",
        ) from exc

    # Store in database
    run_id = store_run(db, metadata, results, error_details)
    logger.info(
        "Stored run %d: %d results, %d error details",
        run_id,
        len(results),
        len(error_details),
    )

    return UploadResponse(
        run_id=run_id,
        log_file=metadata.log_file,
        total_tests=metadata.total_tests,
        total_pass=metadata.total_pass,
        total_fail=metadata.total_fail,
        total_warn=metadata.total_warn,
        total_error=metadata.total_error,
        total_skip=metadata.total_skip,
        execution_secs=metadata.execution_secs,
        test_results_count=len(results),
        error_details_count=len(error_details),
    )


@router.get("/runs", response_model=RunListResponse)
async def list_runs(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """
    List all uploaded log runs with summary stats (paginated).
    """
    runs = get_runs(db, skip=skip, limit=limit)
    total = get_runs_total(db)
    return RunListResponse(runs=runs, total=total)


@router.get("/runs/{run_id}", response_model=RunDetailResponse)
async def get_run_detail(run_id: int, db: Session = Depends(get_db)):
    """
    Get a single run with full summary.

    Includes breakdowns by test type, data layer, and domain.
    """
    run = get_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


@router.get("/runs/{run_id}/errors", response_model=ErrorListResponse)
async def get_run_errors_endpoint(
    run_id: int,
    status: Optional[str] = None,
    test_type: Optional[str] = None,
    data_layer: Optional[str] = None,
    domain: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    Get errors for a run with optional filtering (paginated).
    """
    # Lightweight existence check instead of full get_run
    if not run_exists(db, run_id):
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    errors = get_run_errors(
        db,
        run_id,
        status=status,
        test_type=test_type,
        data_layer=data_layer,
        domain=domain,
        skip=skip,
        limit=limit,
    )
    return ErrorListResponse(run_id=run_id, errors=errors, total=len(errors))


# ---------------------------------------------------------------------------
# Session ↔ Report mapping
# ---------------------------------------------------------------------------


@router.post("/report-sessions", status_code=201)
async def map_session_to_report(
    body: SessionReportMapRequest,
    db: Session = Depends(get_db),
):
    """
    Register a session → report mapping.

    Idempotent: calling twice with the same session_id is a no-op.
    """
    if not run_exists(db, body.report_id):
        raise HTTPException(
            status_code=404, detail=f"Run {body.report_id} not found"
        )
    create_session_report_mapping(db, body.session_id, body.report_id)
    return {"status": "ok"}


@router.get(
    "/report-sessions/{report_id}",
    response_model=PaginatedSessionsResponse,
)
async def list_report_sessions(
    report_id: int,
    limit: int = 10,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """
    Return paginated sessions associated with a specific report,
    sorted by most recent activity.
    """
    if not run_exists(db, report_id):
        raise HTTPException(
            status_code=404, detail=f"Run {report_id} not found"
        )
    return await get_sessions_for_report(db, report_id, limit=limit, offset=offset)


@router.get("/sessions/{session_id}/runs")
async def get_session_runs_endpoint(
    session_id: str,
    db: Session = Depends(get_db),
):
    """
    Return runs/messages for a session by querying the database directly.
    
    This bypasses the AgentOS /sessions/{id}/runs endpoint which doesn't
    work correctly for team sessions.
    """
    runs = await get_session_runs(db, session_id)
    return runs
