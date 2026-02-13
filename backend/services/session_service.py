"""
Session Service -- Map AgentOS sessions to dbt report IDs.
"""

import logging
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from db.tables.session_report_map import SessionReportMapTable

logger = logging.getLogger(__name__)

TEAM_ID = "dbt-team"


def create_session_report_mapping(
    db: Session, session_id: str, report_id: int
) -> None:
    """Register a session→report mapping (idempotent via ON CONFLICT DO NOTHING)."""
    stmt = (
        pg_insert(SessionReportMapTable)
        .values(session_id=session_id, report_id=report_id)
        .on_conflict_do_nothing(index_elements=["session_id"])
    )
    db.execute(stmt)
    db.commit()
    logger.info("Mapped session %s → report %d", session_id, report_id)


def get_session_ids_for_report(db: Session, report_id: int) -> list[str]:
    """Return all session IDs linked to *report_id*."""
    rows = db.execute(
        select(SessionReportMapTable.session_id).where(
            SessionReportMapTable.report_id == report_id
        )
    ).scalars().all()
    return list(rows)


async def get_sessions_for_report(
    db: Session, report_id: int, *, limit: int = 10, offset: int = 0
) -> dict[str, Any]:
    """Return paginated session entries for a report by joining
    our mapping table with the agno_sessions table directly.

    This queries the database directly instead of using the AgentOS HTTP API
    because the /sessions endpoint doesn't properly filter by team_id.

    Returns ``{"sessions": [...], "total": int}``.
    """
    from datetime import datetime, timezone

    # --- total count ---
    count_query = text("""
        SELECT COUNT(*)
        FROM agno_sessions s
        INNER JOIN session_report_map m ON s.session_id = m.session_id
        WHERE m.report_id = :report_id
    """)

    # --- paginated data, sorted by most-recent activity ---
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

    try:
        total: int = db.execute(count_query, {"report_id": report_id}).scalar() or 0

        result = db.execute(
            data_query,
            {"report_id": report_id, "limit": limit, "offset": offset},
        )
        rows = result.fetchall()

        def epoch_to_iso(epoch_val: int | None) -> str | None:
            if epoch_val is None:
                return None
            # Auto-detect seconds vs milliseconds:
            # Values > 1e12 are milliseconds (post-2001 in ms)
            if epoch_val > 1e12:
                epoch_val = epoch_val / 1000
            return datetime.fromtimestamp(epoch_val, tz=timezone.utc).isoformat()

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
    except Exception:
        logger.exception("Failed to fetch sessions from database")
        return {"sessions": [], "total": 0}


async def get_session_runs(
    db: Session, session_id: str
) -> list[dict[str, Any]]:
    """Fetch session runs/messages from the database.
    
    This queries the database directly instead of using the AgentOS HTTP API
    because the /sessions/{id}/runs endpoint returns 404 for team sessions.
    
    Returns a list of runs, each containing messages.
    """
    query = text("""
        SELECT runs
        FROM agno_sessions
        WHERE session_id = :session_id
    """)
    
    try:
        result = db.execute(query, {"session_id": session_id})
        row = result.fetchone()
        
        if not row or row[0] is None:
            return []
        
        runs = row[0]  # This is already a Python list from JSONB
        return runs if isinstance(runs, list) else []
    except Exception:
        logger.exception("Failed to fetch session runs from database")
        return []
