"""
Pydantic response models for the DBT Debug Agent API.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_serializer


# ---------------------------------------------------------------------------
# Upload response
# ---------------------------------------------------------------------------


class UploadResponse(BaseModel):
    run_id: int
    log_file: str
    total_tests: Optional[int] = None
    total_pass: Optional[int] = None
    total_fail: Optional[int] = None
    total_warn: Optional[int] = None
    total_error: Optional[int] = None
    total_skip: Optional[int] = None
    execution_secs: Optional[float] = None
    test_results_count: int
    error_details_count: int


# ---------------------------------------------------------------------------
# Run models
# ---------------------------------------------------------------------------


class RunSummaryItem(BaseModel):
    """Summary of a single dbt run. Supports ``model_validate(orm_obj, from_attributes=True)``."""

    model_config = {"from_attributes": True}

    run_id: int
    log_file: str
    run_timestamp: Optional[str] = None
    dbt_target: Optional[str] = None
    total_models: Optional[int] = None
    total_tests: Optional[int] = None
    total_pass: Optional[int] = None
    total_fail: Optional[int] = None
    total_warn: Optional[int] = None
    total_error: Optional[int] = None
    total_skip: Optional[int] = None
    execution_secs: Optional[float] = None
    imported_at: Optional[datetime] = None

    @field_serializer("imported_at")
    def serialize_imported_at(self, v: Optional[datetime]) -> Optional[str]:
        return v.isoformat() if v else None


class RunListResponse(BaseModel):
    runs: list[RunSummaryItem]
    total: int


# ---------------------------------------------------------------------------
# Run detail models
# ---------------------------------------------------------------------------


class BreakdownItem(BaseModel):
    label: str
    count: int
    total_failing_rows: int = 0


class RunSummaryBreakdown(BaseModel):
    by_type: list[BreakdownItem]
    by_layer: list[BreakdownItem]
    by_domain: list[BreakdownItem]


class RunDetailResponse(RunSummaryItem):
    summary: RunSummaryBreakdown


# ---------------------------------------------------------------------------
# Error models
# ---------------------------------------------------------------------------


class ErrorDetailInfo(BaseModel):
    model_config = {"from_attributes": True}

    source_file: Optional[str] = None
    failure_config: Optional[str] = None
    compiled_sql: Optional[str] = None
    error_message: Optional[str] = None


class ErrorItem(BaseModel):
    model_config = {"from_attributes": True}

    result_id: int
    test_name: str
    status: str
    failure_count: Optional[int] = None
    duration_secs: Optional[float] = None
    test_type: Optional[str] = None
    data_layer: Optional[str] = None
    domain: Optional[str] = None
    model_name: Optional[str] = None
    sequence_num: Optional[int] = None
    timestamp: Optional[str] = None
    error_detail: Optional[ErrorDetailInfo] = None


class ErrorListResponse(BaseModel):
    run_id: int
    errors: list[ErrorItem]
    total: int


# ---------------------------------------------------------------------------
# Session-report mapping models
# ---------------------------------------------------------------------------


class SessionReportMapRequest(BaseModel):
    session_id: str
    report_id: int


class SessionEntryResponse(BaseModel):
    session_id: str
    session_name: str = ""
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    last_message_at: Optional[str] = None


class PaginatedSessionsResponse(BaseModel):
    sessions: list[SessionEntryResponse]
    total: int
