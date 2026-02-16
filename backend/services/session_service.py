"""
Session Service -- Map AgentOS sessions to dbt report IDs.
"""

import functools
import logging
from typing import Any, TypeVar

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from db.tables.session_report_map import SessionReportMapTable
from services.utils import epoch_to_iso

logger = logging.getLogger(__name__)

TEAM_ID = "dbt-team"

T = TypeVar("T")


def _safe_db_call(operation: str, default: T):
    """Decorator: catch database exceptions, log, and return *default*."""
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception:
                logger.exception("Failed to %s", operation)
                return default
        return wrapper
    return decorator


def create_session_report_mapping(
    db: Session, session_id: str, report_id: int
) -> None:
    """Register a session->report mapping (idempotent via ON CONFLICT DO NOTHING)."""
    stmt = (
        pg_insert(SessionReportMapTable)
        .values(session_id=session_id, report_id=report_id)
        .on_conflict_do_nothing(index_elements=["session_id"])
    )
    db.execute(stmt)
    db.commit()
    logger.info("Mapped session %s -> report %d", session_id, report_id)


def get_session_ids_for_report(db: Session, report_id: int) -> list[str]:
    """Return all session IDs linked to *report_id*."""
    rows = db.execute(
        select(SessionReportMapTable.session_id).where(
            SessionReportMapTable.report_id == report_id
        )
    ).scalars().all()
    return list(rows)


@_safe_db_call("fetch sessions from database", {"sessions": [], "total": 0})
def get_sessions_for_report(
    db: Session, report_id: int, *, limit: int = 10, offset: int = 0
) -> dict[str, Any]:
    """Return paginated session entries for a report by joining
    our mapping table with the agno_sessions table directly.

    Raw SQL is used here because ``agno_sessions`` is an internal AgentOS
    table without an ORM model in our codebase, and the AgentOS HTTP API
    ``/sessions`` endpoint does not properly filter by team_id.

    Returns ``{"sessions": [...], "total": int}``.
    """
    count_query = text("""
        SELECT COUNT(*)
        FROM agno_sessions s
        INNER JOIN session_report_map m ON s.session_id = m.session_id
        WHERE m.report_id = :report_id
    """)

    data_query = text("""
        SELECT
            s.session_id,
            s.session_data->>'session_name' as session_name,
            s.created_at,
            s.updated_at
        FROM agno_sessions s
        INNER JOIN session_report_map m ON s.session_id = m.session_id
        WHERE m.report_id = :report_id
        ORDER BY s.updated_at DESC NULLS LAST
        LIMIT :limit OFFSET :offset
    """)

    total: int = db.execute(count_query, {"report_id": report_id}).scalar() or 0

    result = db.execute(
        data_query,
        {"report_id": report_id, "limit": limit, "offset": offset},
    )
    rows = result.fetchall()

    sessions = [
        {
            "session_id": row[0],
            "session_name": row[1] or "",
            "created_at": epoch_to_iso(row[2]),
            "updated_at": epoch_to_iso(row[3]),
            "last_message_at": epoch_to_iso(row[3]),
        }
        for row in rows
    ]

    return {"sessions": sessions, "total": total}


def _merge_member_runs_into_team_runs(
    runs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Filter out member agent runs and merge their tool calls into parent team runs.

    In a Team (Supervisor) session, each user interaction produces:
      - A team-level run (has ``team_id``, no ``parent_run_id``) with a
        ``delegate_task_to_member`` tool call.
      - One or more member runs (have ``parent_run_id`` pointing to the team
        run, and ``agent_id``/``agent_name``).

    The frontend should only see team-level runs.  Member tool calls are
    merged into the parent team run so that the user sees the full set of
    tools that were invoked, tagged with the originating agent name.
    """
    run_by_id: dict[str, dict[str, Any]] = {}
    member_runs: list[dict[str, Any]] = []
    team_runs: list[dict[str, Any]] = []

    for run in runs:
        run_id = run.get("run_id")
        if run_id:
            run_by_id[run_id] = run

        parent_run_id = run.get("parent_run_id")
        if parent_run_id:
            member_runs.append(run)
        else:
            team_runs.append(run)

    for member in member_runs:
        parent_id = member.get("parent_run_id")
        parent = run_by_id.get(parent_id) if parent_id else None
        if parent is None:
            continue

        agent_name = member.get("agent_name") or member.get("agent_id") or "unknown"
        member_tools = member.get("tools") or []

        if not parent.get("tools"):
            parent["tools"] = []

        for tool in member_tools:
            tool_copy = dict(tool)
            tool_copy["agent_name"] = agent_name
            parent["tools"].append(tool_copy)

        # Remove the internal delegate_task_to_member tool from the parent
        # since its result is now represented by the merged member tools.
        parent["tools"] = [
            t for t in parent["tools"]
            if t.get("tool_name") != "delegate_task_to_member"
        ]

    return team_runs


@_safe_db_call("fetch session runs from database", [])
def get_session_runs(
    db: Session, session_id: str
) -> list[dict[str, Any]]:
    """Fetch session runs/messages from the database.

    Raw SQL is used because ``agno_sessions`` is an internal AgentOS table,
    and the ``/sessions/{id}/runs`` API endpoint returns 404 for team sessions.

    Returns only team-level runs with member tool calls merged in.
    """
    query = text("""
        SELECT runs
        FROM agno_sessions
        WHERE session_id = :session_id
    """)

    result = db.execute(query, {"session_id": session_id})
    row = result.fetchone()

    if not row or row[0] is None:
        return []

    runs = row[0]  # This is already a Python list from JSONB
    if not isinstance(runs, list):
        return []

    return _merge_member_runs_into_team_runs(runs)
