"""
Session Service -- Map AgentOS sessions to dbt report IDs.
"""

import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from db.tables.session_report_map import SessionReportMapTable

logger = logging.getLogger(__name__)

AGENT_ID = "dbt-assistant"
AGENT_OS_BASE = "http://localhost:7777"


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
    db: Session, report_id: int
) -> list[dict[str, Any]]:
    """Return full session entries for a report by intersecting
    our mapping table with AgentOS session data."""
    mapped_ids = set(get_session_ids_for_report(db, report_id))
    if not mapped_ids:
        return []

    # Fetch all sessions from AgentOS
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{AGENT_OS_BASE}/sessions",
                params={"agent_id": AGENT_ID},
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        logger.exception("Failed to fetch sessions from AgentOS")
        # Fallback: return minimal entries from mapping table only
        return [
            {"session_id": sid, "session_name": "", "created_at": None}
            for sid in mapped_ids
        ]

    # AgentOS may return {data: [...]} or bare [...]
    sessions: list[dict[str, Any]] = data if isinstance(data, list) else data.get("data", [])

    # Filter to only sessions belonging to this report
    filtered = [s for s in sessions if s.get("session_id") in mapped_ids]

    # Sort by created_at descending (ISO strings sort lexicographically)
    filtered.sort(key=lambda s: s.get("created_at") or "", reverse=True)
    return filtered
