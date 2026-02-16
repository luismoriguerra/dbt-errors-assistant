---
name: entity-session-wrapping
description: "Build apps that wrap AgentOS sessions and runs with domain entities. Use when linking chat sessions to business objects (e.g., reports, tickets, documents), scoping session lists per entity, injecting entity context into agent conversations, or managing team run merging. Covers database mapping, backend services, API routes, and frontend session management."
---

# Entity-Session Wrapping

Build apps where **domain entities** (reports, tickets, documents, projects) own and scope **AgentOS chat sessions**. This pattern lets users have multiple scoped chat conversations per entity, with context injection, URL-persisted sessions, entity-filtered sidebars, and team run merging.

Reference implementation: this project's dbt run + assistant chat system.

## Quick Start Checklist

1. Create a **mapping table** (`session_entity_map`) linking `session_id` to your entity's primary key
2. Create an **Alembic migration** for the mapping table
3. Create a **session service** with mapping CRUD, paginated session listing, and run fetching
4. Create **API routes** for mapping sessions to entities, listing sessions, and fetching runs
5. On the frontend, **persist session ID in the URL** via `nuqs`
6. On first message, **create the mapping** and **inject entity context**
7. Build an **entity-scoped sidebar** that only shows sessions for the current entity

## Architecture Overview

```
Frontend                          Backend                         Database
--------                          -------                         --------
                                                                  
URL ?session=UUID   ---------->   POST /api/entity-sessions   --> session_entity_map
                                  (create mapping)                (session_id, entity_id)
                                                                  
useAgentStream      ---------->   POST /teams/{id}/runs       --> agno_sessions
(SSE streaming)                   (AgentOS handles this)          (session_data, runs JSONB)
                                                                  
Sidebar             ---------->   GET /api/entity-sessions/N  --> JOIN session_entity_map
(filtered list)                   (paginated, filtered)           + agno_sessions
                                                                  
loadSession()       ---------->   GET /api/sessions/{id}/runs --> agno_sessions.runs
(load history)                    (merged team runs)              (JSONB array)
```

## Database Layer -- Mapping Table

### ORM Model

Create a mapping table that links AgentOS session IDs (UUIDs) to your domain entity's primary key.

```python
# db/tables/session_entity_map.py
from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.expression import text
from sqlalchemy.types import DateTime

from db.tables.base import Base


class SessionEntityMapTable(Base):
    __tablename__ = "session_entity_map"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )
    entity_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("your_entities.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    __table_args__ = (
        Index("idx_session_entity_map_session_id", "session_id"),
        Index("idx_session_entity_map_entity_id", "entity_id"),
    )
```

Key design decisions:

- `session_id` is **unique** -- each AgentOS session belongs to exactly one entity
- `entity_id` has an **index** -- efficient lookup of all sessions for an entity
- `entity_id` has a **foreign key** -- referential integrity to your domain table
- `created_at` uses `server_default=text("now()")` -- set by the database, not Python

### Alembic Migration

```python
# db/migrations/versions/xxxx_add_session_entity_map.py
def upgrade() -> None:
    op.create_table('session_entity_map',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('session_id', sa.String(length=255), nullable=False),
        sa.Column('entity_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['entity_id'], ['your_entities.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('session_id')
    )
    op.create_index('idx_session_entity_map_entity_id',
                     'session_entity_map', ['entity_id'], unique=False)
    op.create_index('idx_session_entity_map_session_id',
                     'session_entity_map', ['session_id'], unique=False)

def downgrade() -> None:
    op.drop_index('idx_session_entity_map_session_id',
                   table_name='session_entity_map')
    op.drop_index('idx_session_entity_map_entity_id',
                   table_name='session_entity_map')
    op.drop_table('session_entity_map')
```

Generate the migration with: `alembic revision --autogenerate -m "add session_entity_map"`

## Backend Service Layer

### Session Service

The service handles four operations: create mapping, get session IDs, get paginated sessions (with AgentOS metadata), and get session runs.

```python
# services/session_service.py
import functools
import logging
from typing import Any, TypeVar

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from db.tables.session_entity_map import SessionEntityMapTable

logger = logging.getLogger(__name__)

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


def create_session_entity_mapping(
    db: Session, session_id: str, entity_id: int
) -> None:
    """Register a session->entity mapping (idempotent via ON CONFLICT DO NOTHING)."""
    stmt = (
        pg_insert(SessionEntityMapTable)
        .values(session_id=session_id, entity_id=entity_id)
        .on_conflict_do_nothing(index_elements=["session_id"])
    )
    db.execute(stmt)
    db.commit()
    logger.info("Mapped session %s -> entity %d", session_id, entity_id)


def get_session_ids_for_entity(db: Session, entity_id: int) -> list[str]:
    """Return all session IDs linked to an entity."""
    rows = db.execute(
        select(SessionEntityMapTable.session_id).where(
            SessionEntityMapTable.entity_id == entity_id
        )
    ).scalars().all()
    return list(rows)
```

### Paginated Session Listing (joining agno_sessions)

AgentOS stores sessions in an internal `agno_sessions` table. To list sessions scoped to your entity, use raw SQL to join the mapping table with `agno_sessions`.

```python
@_safe_db_call("fetch sessions from database", {"sessions": [], "total": 0})
def get_sessions_for_entity(
    db: Session, entity_id: int, *, limit: int = 10, offset: int = 0
) -> dict[str, Any]:
    """Return paginated session entries for an entity.

    Raw SQL is used because agno_sessions is an internal AgentOS table
    without an ORM model in our codebase.
    """
    count_query = text("""
        SELECT COUNT(*)
        FROM agno_sessions s
        INNER JOIN session_entity_map m ON s.session_id = m.session_id
        WHERE m.entity_id = :entity_id
    """)

    data_query = text("""
        SELECT
            s.session_id,
            s.session_data->>'session_name' as session_name,
            s.created_at,
            s.updated_at
        FROM agno_sessions s
        INNER JOIN session_entity_map m ON s.session_id = m.session_id
        WHERE m.entity_id = :entity_id
        ORDER BY s.updated_at DESC NULLS LAST
        LIMIT :limit OFFSET :offset
    """)

    total = db.execute(count_query, {"entity_id": entity_id}).scalar() or 0
    rows = db.execute(
        data_query,
        {"entity_id": entity_id, "limit": limit, "offset": offset},
    ).fetchall()

    sessions = [
        {
            "session_id": row[0],
            "session_name": row[1] or "",
            "created_at": row[2],
            "updated_at": row[3],
        }
        for row in rows
    ]

    return {"sessions": sessions, "total": total}
```

### Fetching Session Runs (with Team Run Merging)

When using a Team (Supervisor pattern), each user message produces a team-level run plus one or more member runs. The frontend should only see team-level runs with member tool calls merged in.

```python
@_safe_db_call("fetch session runs from database", [])
def get_session_runs(db: Session, session_id: str) -> list[dict[str, Any]]:
    """Fetch session runs/messages from the database.

    Raw SQL is used because agno_sessions is an internal AgentOS table,
    and the /sessions/{id}/runs API endpoint returns 404 for team sessions.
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

    runs = row[0]  # Already a Python list from JSONB
    if not isinstance(runs, list):
        return []

    return _merge_member_runs_into_team_runs(runs)


def _merge_member_runs_into_team_runs(
    runs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge member agent tool calls into parent team runs.

    Team sessions produce:
      - Team-level runs (have team_id, no parent_run_id)
      - Member runs (have parent_run_id pointing to team run)

    This function:
      1. Separates team runs from member runs
      2. Copies member tool calls into the parent, tagged with agent_name
      3. Removes internal delegate_task_to_member tool calls
    """
    run_by_id: dict[str, dict[str, Any]] = {}
    member_runs: list[dict[str, Any]] = []
    team_runs: list[dict[str, Any]] = []

    for run in runs:
        run_id = run.get("run_id")
        if run_id:
            run_by_id[run_id] = run
        if run.get("parent_run_id"):
            member_runs.append(run)
        else:
            team_runs.append(run)

    for member in member_runs:
        parent_id = member.get("parent_run_id")
        parent = run_by_id.get(parent_id) if parent_id else None
        if parent is None:
            continue

        agent_name = (
            member.get("agent_name") or member.get("agent_id") or "unknown"
        )
        member_tools = member.get("tools") or []

        if not parent.get("tools"):
            parent["tools"] = []

        for tool in member_tools:
            tool_copy = dict(tool)
            tool_copy["agent_name"] = agent_name
            parent["tools"].append(tool_copy)

        parent["tools"] = [
            t for t in parent["tools"]
            if t.get("tool_name") != "delegate_task_to_member"
        ]

    return team_runs
```

## API Routes

### Pydantic Schemas

```python
# api/schemas.py
from typing import Optional
from pydantic import BaseModel


class SessionEntityMapRequest(BaseModel):
    session_id: str
    entity_id: int


class SessionEntryResponse(BaseModel):
    session_id: str
    session_name: str = ""
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    last_message_at: Optional[str] = None


class PaginatedSessionsResponse(BaseModel):
    sessions: list[SessionEntryResponse]
    total: int
```

### FastAPI Endpoints

Three endpoints cover the full session-entity lifecycle:

```python
# api/routes.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.schemas import (
    PaginatedSessionsResponse,
    SessionEntityMapRequest,
)
from db.session import get_db
from services.session_service import (
    create_session_entity_mapping,
    get_session_runs,
    get_sessions_for_entity,
)

router = APIRouter(prefix="/api", tags=["sessions"])


@router.post("/entity-sessions", status_code=201)
async def map_session_to_entity(
    body: SessionEntityMapRequest,
    db: Session = Depends(get_db),
):
    """Register a session -> entity mapping. Idempotent."""
    # Validate entity exists (replace with your own check)
    create_session_entity_mapping(db, body.session_id, body.entity_id)
    return {"status": "ok"}


@router.get(
    "/entity-sessions/{entity_id}",
    response_model=PaginatedSessionsResponse,
)
async def list_entity_sessions(
    entity_id: int,
    limit: int = 10,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Return paginated sessions for an entity, sorted by most recent."""
    return get_sessions_for_entity(
        db, entity_id, limit=limit, offset=offset
    )


@router.get("/sessions/{session_id}/runs")
async def get_session_runs_endpoint(
    session_id: str,
    db: Session = Depends(get_db),
):
    """Return runs/messages for a session (bypasses AgentOS API)."""
    return get_session_runs(db, session_id)
```

## Frontend -- Session Management

### URL State Persistence

Use `nuqs` to persist the active session ID in the URL query string. This ensures sessions survive page refreshes and enables shareable links.

```typescript
import { useQueryState } from "nuqs";

const [sessionParam, setSessionParam] = useQueryState("session");

// Create new session
const newId = crypto.randomUUID();
setSessionParam(newId);

// Clear session (new chat)
setSessionParam(null);
```

### Session Creation Flow

When the user sends their first message, three things happen simultaneously:

1. Generate a UUID for the session
2. Map the session to the entity via the API
3. Persist the session ID in the URL

```typescript
const handleSend = useCallback(
  async (userMessage: string) => {
    // Inject entity context on first message
    const messageToSend = isFirstMessageRef.current
      ? `[Context: Analyzing entity_id=${entityId}]\n\n${userMessage}`
      : userMessage;
    isFirstMessageRef.current = false;

    // Create or reuse session
    const effectiveSessionId = sessionParam ?? crypto.randomUUID();

    if (!sessionParam) {
      setSessionId(effectiveSessionId);
      setSessionParam(effectiveSessionId);

      // Map session to entity (fire-and-forget)
      createSessionEntityMapping(effectiveSessionId, entityId).catch((err) =>
        console.warn("Failed to map session to entity:", err)
      );
    }

    await sendMessage(TEAM_ID, messageToSend, effectiveSessionId);

    if (!sessionParam) {
      bumpRefresh(); // trigger sidebar refetch
    }
  },
  [entityId, sendMessage, sessionParam, setSessionParam, setSessionId, bumpRefresh]
);
```

### Loading Previous Sessions

```typescript
const handleSelectSession = useCallback(
  async (selectedSessionId: string) => {
    setSessionParam(selectedSessionId);  // URL
    setSessionId(selectedSessionId);      // hook state
    await loadSession(selectedSessionId); // fetch messages
  },
  [setSessionParam, setSessionId, loadSession]
);
```

### API Client Functions

```typescript
// lib/api.ts
import { apiFetch } from "@/lib/fetch";

export async function getEntitySessions(
  entityId: number,
  limit = 10,
  offset = 0
): Promise<PaginatedSessions> {
  return apiFetch<PaginatedSessions>(
    `/api/entity-sessions/${entityId}?limit=${limit}&offset=${offset}`
  );
}

export async function createSessionEntityMapping(
  sessionId: string,
  entityId: number
): Promise<void> {
  await apiFetch("/api/entity-sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, entity_id: entityId }),
  });
}

export async function deleteSession(sessionId: string): Promise<void> {
  await apiFetch(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}
```

## Frontend -- Context Injection

### First-Message Context Pattern

Prepend entity context to the first message of each session so the agent knows what entity it is working with. Use a mutable ref to track whether the first message has been sent.

```typescript
const isFirstMessageRef = useRef(true);

const handleSend = async (userMessage: string) => {
  const messageToSend = isFirstMessageRef.current
    ? `[Context: Analyzing entity_id=${entityId}]\n\n${userMessage}`
    : userMessage;
  isFirstMessageRef.current = false;

  await sendMessage(TEAM_ID, messageToSend, effectiveSessionId);
};
```

When loading an existing session, mark the first message as already sent:

```typescript
useEffect(() => {
  if (sessionParam && !hasAutoMessage) {
    setSessionId(sessionParam);
    loadSession(sessionParam);
    isFirstMessageRef.current = false; // context was already injected
  }
}, []);
```

### Auto-Message Hook (Deep Links)

Support "Ask assistant" buttons that deep-link into the chat with a pre-filled question. The hook detects an `autoMessage` query param, creates a new session, sends the message with context, and cleans the URL.

```typescript
// hooks/use-auto-message.ts
export function useAutoMessage(opts: UseAutoMessageOptions): boolean {
  const sentRef = useRef(false);
  const autoMessage = opts.searchParams.get("autoMessage");

  useEffect(() => {
    if (!autoMessage || sentRef.current) return;
    sentRef.current = true;

    const decoded = decodeURIComponent(autoMessage);
    const newSessionId = crypto.randomUUID();

    opts.clearMessages();
    opts.setSessionId(newSessionId);
    opts.setSessionParam(newSessionId);

    // Clean URL
    const url = new URL(window.location.href);
    url.searchParams.delete("autoMessage");
    url.searchParams.set("session", newSessionId);
    window.history.replaceState({}, "", url.toString());

    const messageToSend =
      `[Context: Analyzing entity_id=${opts.entityId}]\n\n${decoded}`;
    opts.isFirstMessageRef.current = false;

    createSessionEntityMapping(newSessionId, opts.entityId).catch(console.warn);

    opts.sendMessage(opts.teamId, messageToSend, newSessionId).then(() => {
      opts.onSessionCreated();
    });
  }, []);

  return !!autoMessage;
}
```

Usage from the entity detail page:

```
/entity/42/assistant?autoMessage=Please%20review%20the%20latest%20errors
```

## Frontend -- Entity-Scoped Sidebar

The sidebar lists only sessions belonging to the current entity. It supports pagination, deletion, and automatic refresh when new sessions are created.

```typescript
// components/assistant/entity-sidebar.tsx
interface EntitySidebarProps {
  teamId: string;
  entityId: number;
  currentSessionId: string | null;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  refreshKey: number; // increment to trigger refetch
}

export function EntitySidebar({
  entityId,
  currentSessionId,
  onNewChat,
  onSelectSession,
  refreshKey,
}: EntitySidebarProps) {
  const [sessions, setSessions] = useState<SessionEntry[]>([]);
  const [total, setTotal] = useState(0);

  // Fetch first page whenever entity or refreshKey changes
  useEffect(() => {
    let cancelled = false;
    async function load() {
      const data = await getEntitySessions(entityId, PAGE_SIZE, 0);
      if (!cancelled) {
        setSessions(data.sessions);
        setTotal(data.total);
      }
    }
    load();
    return () => { cancelled = true; };
  }, [entityId, refreshKey]);

  // Load more (pagination)
  const handleLoadMore = async () => {
    const data = await getEntitySessions(
      entityId, PAGE_SIZE, sessions.length
    );
    setSessions((prev) => [...prev, ...data.sessions]);
    setTotal(data.total);
  };

  const handleDelete = async (sessionId: string) => {
    await deleteSession(sessionId);
    setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
    setTotal((prev) => Math.max(0, prev - 1));
    if (currentSessionId === sessionId) onNewChat();
  };

  // Render session list with select, delete, and "load more"
}
```

### Refresh Pattern

The parent page controls when the sidebar refetches by incrementing a `refreshKey`:

```typescript
const [refreshKey, setRefreshKey] = useState(0);
const bumpRefresh = useCallback(() => setRefreshKey((p) => p + 1), []);

// After first message creates a new session:
if (!sessionParam) {
  bumpRefresh();
}
```

## Page Orchestration

The assistant page ties everything together:

```typescript
export default function AssistantPage({ params }) {
  const entityId = parseInt(use(params).id, 10);

  // 1. Stream hook
  const { messages, isStreaming, sendMessage, loadSession, ... } = useAgentStream();

  // 2. URL state
  const [sessionParam, setSessionParam] = useQueryState("session");

  // 3. First-message tracking
  const isFirstMessageRef = useRef(true);

  // 4. Auto-message (deep links)
  const hasAutoMessage = useAutoMessage({ entityId, teamId: TEAM_ID, ... });

  // 5. Load session on mount
  useEffect(() => {
    if (sessionParam && !hasAutoMessage) {
      setSessionId(sessionParam);
      loadSession(sessionParam);
      isFirstMessageRef.current = false;
    }
  }, []);

  // 6. Sidebar refresh key
  const [refreshKey, setRefreshKey] = useState(0);
  const bumpRefresh = useCallback(() => setRefreshKey((p) => p + 1), []);

  // 7. Layout
  return (
    <div className="flex">
      <EntitySidebar
        entityId={entityId}
        currentSessionId={sessionParam}
        onNewChat={handleNewChat}
        onSelectSession={handleSelectSession}
        refreshKey={refreshKey}
      />
      <AssistantChat
        messages={messages}
        isStreaming={isStreaming}
        onSend={handleSend}
        onCancel={cancelStream}
      />
    </div>
  );
}
```

## Anti-Patterns

| Do NOT | Do Instead |
|--------|------------|
| Forget to call `createSessionEntityMapping` after session creation | Map session to entity immediately in `handleSend` before streaming |
| Store session ID only in React state | Persist in URL via `nuqs` so sessions survive page refreshes |
| Show all sessions in the sidebar | Filter by entity ID using the mapping table |
| Return raw team runs with member sub-runs | Use `_merge_member_runs_into_team_runs` to flatten for display |
| Skip context injection on first message | Always prepend `[Context: ...]` so the agent knows the entity scope |
| Make the mapping call blocking | Fire-and-forget with `.catch(console.warn)` -- don't block the stream |
| Forget `isFirstMessageRef.current = false` on session load | Set it in the mount effect when loading an existing session |
| Use the AgentOS `/sessions/{id}/runs` API for team sessions | Query `agno_sessions` table directly -- the API returns 404 for teams |
| Reference `delegate_task_to_member` tool calls in the UI | Filter them out during run merging -- they are internal delegation |
| Create multiple mappings for the same session | Use `ON CONFLICT DO NOTHING` for idempotent inserts |

## Additional Resources

- Agent streaming patterns: [../agent-streaming/SKILL.md](../agent-streaming/SKILL.md)
- Agno development guide: [../agno-development/SKILL.md](../agno-development/SKILL.md)
- Agno UI patterns: [../agno-ui/SKILL.md](../agno-ui/SKILL.md)
- Database migrations: [../agno-db-migrations/SKILL.md](../agno-db-migrations/SKILL.md)
