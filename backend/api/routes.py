"""
Custom API routes for the DBT Debug Agent.
"""

from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from db.session import get_db
from services.log_parser import parse_log_content
from services.db_service import store_run, get_runs, get_run, get_run_errors

router = APIRouter(prefix="/api", tags=["dbt"])


@router.post("/upload-logs")
async def upload_logs(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload a dbt log file, parse it, and store the results.

    Accepts .log or .txt files containing dbt console output.

    Returns:
        Run summary with run_id and error counts.
    """
    # Validate file type
    if file.filename:
        if not (
            file.filename.endswith(".log")
            or file.filename.endswith(".txt")
            or file.filename.endswith(".json")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid file type. Please upload a .log, .txt, or .json file.",
            )

    # Read file content
    content = await file.read()
    try:
        content_str = content.decode("utf-8")
    except UnicodeDecodeError:
        content_str = content.decode("utf-8", errors="replace")

    # Parse the log content
    filename = file.filename or "uploaded_log"
    metadata, results, error_details = parse_log_content(filename, content_str)

    # Store in database
    run_id = store_run(db, metadata, results, error_details)

    # Return summary
    return {
        "run_id": run_id,
        "log_file": metadata.log_file,
        "total_tests": metadata.total_tests,
        "total_pass": metadata.total_pass,
        "total_fail": metadata.total_fail,
        "total_warn": metadata.total_warn,
        "total_error": metadata.total_error,
        "total_skip": metadata.total_skip,
        "execution_secs": metadata.execution_secs,
        "test_results_count": len(results),
        "error_details_count": len(error_details),
    }


@router.get("/runs")
async def list_runs(db: Session = Depends(get_db)):
    """
    List all uploaded log runs with summary stats.

    Returns:
        List of runs ordered by import date (newest first).
    """
    runs = get_runs(db)
    return {"runs": runs}


@router.get("/runs/{run_id}")
async def get_run_detail(run_id: int, db: Session = Depends(get_db)):
    """
    Get a single run with full summary.

    Includes breakdowns by test type, data layer, and domain.

    Returns:
        Run details with summary breakdowns.
    """
    run = get_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


@router.get("/runs/{run_id}/errors")
async def get_run_errors_endpoint(
    run_id: int,
    status: Optional[str] = None,
    test_type: Optional[str] = None,
    data_layer: Optional[str] = None,
    domain: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Get errors for a run with optional filtering.

    Query parameters:
        status: Filter by status (FAIL, ERROR, WARN)
        test_type: Filter by test type (not_null, unique, etc.)
        data_layer: Filter by data layer (bronze, silver, gold, platinum)
        domain: Filter by domain

    Returns:
        List of errors with details.
    """
    # Verify run exists
    run = get_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    errors = get_run_errors(
        db,
        run_id,
        status=status,
        test_type=test_type,
        data_layer=data_layer,
        domain=domain,
    )
    return {"run_id": run_id, "errors": errors, "total": len(errors)}
