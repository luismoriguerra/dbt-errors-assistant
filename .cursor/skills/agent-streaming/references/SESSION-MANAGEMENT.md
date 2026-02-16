# Session Management

Deep dive into session lifecycle, API endpoints, database schema, team run merging, pagination, and background polling.

## Session Lifecycle

```
1. CREATE                          2. USE
   User sends first message           User sends subsequent messages
   |                                  |
   +-> crypto.randomUUID()            +-> sendMessage(teamId, msg, sessionId)
   +-> setSessionParam(id)            +-> AgentOS appends run to session
   +-> createSessionReportMapping()
   +-> sendMessage(teamId, msg, id)

3. LOAD                            4. LIST
   User selects session in sidebar    Sidebar loads sessions for report
   |                                  |
   +-> setSessionParam(id)            +-> getAgentSessions(reportId, limit, offset)
   +-> setSessionId(id)               +-> Display in sidebar with pagination
   +-> loadSession(id)

5. DELETE                           6. NEW CHAT
   User clicks delete button           User clicks "New Chat"
   |                                   |
   +-> deleteSession(id)               +-> clearMessages()
   +-> Remove from local state         +-> setSessionParam(null)
   +-> If current, start new chat      +-> isFirstMessageRef.current = true
```

## Database Schema

### `agno_sessions` (AgentOS internal table)

This table is managed by AgentOS. No ORM model exists in the codebase -- raw SQL is used to query it.

| Column | Type | Description |
|--------|------|-------------|
| `session_id` | `VARCHAR` | UUID, primary key |
| `session_data` | `JSONB` | Contains `session_name` and other metadata |
| `runs` | `JSONB` | Array of run objects (the full conversation) |
| `created_at` | `TIMESTAMP` | Session creation time |
| `updated_at` | `TIMESTAMP` | Last update time |

### `session_report_map` (Custom table)

Links AgentOS sessions to dbt report IDs. Defined in `backend/db/tables/session_report_map.py`.

| Column | Type | Description |
|--------|------|-------------|
| `id` | `Integer` | Primary key, auto-increment |
| `session_id` | `String(255)` | Unique, references AgentOS session |
| `report_id` | `Integer` | FK to `dbt_runs.run_id` |
| `created_at` | `DateTime` | Server default `now()` |

Indexes: `idx_session_report_map_session_id`, `idx_session_report_map_report_id`

```python
class SessionReportMapTable(Base):
    __tablename__ = "session_report_map"

    id = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id = mapped_column(String(255), unique=True, nullable=False)
    report_id = mapped_column(Integer, ForeignKey("dbt_runs.run_id"), nullable=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=text("now()"))
```

## API Endpoints

### POST `/api/report-sessions` -- Create mapping

Creates a session-to-report mapping. Idempotent via `ON CONFLICT DO NOTHING`.

**Request:**
```json
{
  "session_id": "uuid-string",
  "report_id": 123
}
```

**Frontend:**
```typescript
export async function createSessionReportMapping(
  sessionId: string,
  reportId: number
): Promise<void> {
  await apiFetch("/api/report-sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, report_id: reportId }),
  });
}
```

### GET `/api/report-sessions/{reportId}` -- List sessions

Returns paginated sessions for a report by joining `session_report_map` with `agno_sessions`.

**Query params:** `limit` (default 10), `offset` (default 0)

**Response:**
```json
{
  "sessions": [
    {
      "session_id": "uuid",
      "session_name": "string",
      "created_at": "iso-date",
      "updated_at": "iso-date",
      "last_message_at": "iso-date"
    }
  ],
  "total": 42
}
```

**Backend SQL:**
```sql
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
```

**Frontend:**
```typescript
export async function getAgentSessions(
  reportId: number, limit = 10, offset = 0
): Promise<PaginatedSessions> {
  return apiFetch<PaginatedSessions>(
    `/api/report-sessions/${reportId}?limit=${limit}&offset=${offset}`
  );
}
```

### GET `/api/sessions/{sessionId}/runs` -- Fetch runs

Fetches runs from the `agno_sessions.runs` JSONB column. Returns team-level runs with member tool calls merged in.

**Backend** (`backend/services/session_service.py`):
```python
def get_session_runs(db: Session, session_id: str) -> list[dict]:
    query = text("SELECT runs FROM agno_sessions WHERE session_id = :session_id")
    result = db.execute(query, {"session_id": session_id})
    row = result.fetchone()
    runs = row[0]  # already a Python list from JSONB
    return _merge_member_runs_into_team_runs(runs)
```

**Frontend loading** (`frontend/src/hooks/use-message-state.ts`):
```typescript
const loadSession = async (agentSessionId: string) => {
  const res = await fetch(`${API_BASE_URL}/api/sessions/${agentSessionId}/runs`);
  const data = await res.json();

  const loaded: ChatMessage[] = [];
  for (const run of data) {
    // Extract user input
    const userInput = run.input?.input_content || run.run_input;
    if (userInput) {
      loaded.push({ role: "user", content: userInput, created_at: run.created_at });
    }
    // Extract agent response with tool calls
    if (run.content) {
      const toolCalls = (run.tools || []).map(tool => ({
        role: "tool",
        content: tool.result || null,
        tool_call_id: tool.tool_call_id || "",
        tool_name: tool.tool_name || "",
        tool_args: tool.tool_args || {},
        completed: true,
        agent_name: tool.agent_name,
        ...
      }));
      loaded.push({ role: "agent", content: run.content, tool_calls: toolCalls });
    }
  }
  setMessages(loaded);
};
```

### DELETE `/sessions/{sessionId}` -- Delete session

Deletes a session from AgentOS.

```typescript
export async function deleteSession(sessionId: string): Promise<void> {
  await apiFetch(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}
```

## Team Run Merging

The backend merges member runs into team runs before returning them to the frontend. This is implemented in `_merge_member_runs_into_team_runs()` in `backend/services/session_service.py`.

### How it works

A team session produces two types of runs per user interaction:

1. **Team run**: Has `team_id`, no `parent_run_id`. Contains the team leader's response and `delegate_task_to_member` tool calls.
2. **Member runs**: Have `parent_run_id` pointing to the team run. Contain the individual agent's tool calls and results.

The merge algorithm:

```python
def _merge_member_runs_into_team_runs(runs):
    # 1. Separate team runs from member runs
    for run in runs:
        if run.get("parent_run_id"):
            member_runs.append(run)
        else:
            team_runs.append(run)

    # 2. For each member run, merge its tools into the parent team run
    for member in member_runs:
        parent = run_by_id.get(member["parent_run_id"])
        agent_name = member.get("agent_name") or "unknown"

        for tool in member.get("tools", []):
            tool_copy = dict(tool)
            tool_copy["agent_name"] = agent_name  # tag with origin
            parent["tools"].append(tool_copy)

        # Remove delegate_task_to_member (internal delegation tool)
        parent["tools"] = [
            t for t in parent["tools"]
            if t.get("tool_name") != "delegate_task_to_member"
        ]

    return team_runs  # only team-level runs, with merged member tools
```

Result: The frontend receives a flat list of team runs where each run's `tools` array includes tool calls from all member agents, tagged with `agent_name`.

## Pagination Pattern

The sidebar uses offset-based pagination:

```typescript
const PAGE_SIZE = 10;

// Initial load
const data = await getAgentSessions(reportId, PAGE_SIZE, 0);
setSessions(data.sessions);
setTotal(data.total);

// Load more
const handleLoadMore = async () => {
  const data = await getAgentSessions(reportId, PAGE_SIZE, sessions.length);
  setSessions(prev => [...prev, ...data.sessions]);
  setTotal(data.total);
};

const hasMore = sessions.length < total;
```

The sidebar re-fetches the first page whenever `refreshKey` changes (incremented after new session creation).

## Background Polling (`frontend/src/hooks/use-background-polling.ts`)

Polls session data while a background analysis is running, allowing the chat to update in real-time:

```typescript
interface UseBackgroundPollingOptions {
  sessionId: string | null;
  analyses: Map<string, Analysis>;
  loadSession: (id: string) => Promise<void>;
  onCompleted: () => void;
}
```

Behavior:
- Finds a matching `Analysis` for the current `sessionId`
- If status is `"running"`, polls `loadSession` every 3 seconds
- When status changes from `"running"`, does a final reload and calls `onCompleted`
- Cleans up interval on unmount

```typescript
useEffect(() => {
  if (analysis.status === "running") {
    pollRef.current = setInterval(() => loadSession(sessionId), 3000);
  } else {
    // Finished -- final reload and stop
    clearInterval(pollRef.current);
    loadSession(sessionId);
    onCompleted();
  }
}, [sessionId, analyses, loadSession, onCompleted]);
```

## Background Analysis Context

`BackgroundAnalysisProvider` enables fire-and-forget analysis that runs in the background while the user navigates elsewhere:

```typescript
interface Analysis {
  key: string;
  sessionId: string;
  status: "running" | "completed" | "error";
  reportId: number;
  startedAt: number;
}

// Start a background analysis
const sessionId = startAnalysis(key, reportId, message);

// Check status
const analysis = getAnalysis(key);
```

The provider:
1. Creates a new session with `crypto.randomUUID()`
2. Maps it to the report via `createSessionReportMapping`
3. Streams the response in a fire-and-forget async IIFE
4. Updates status to `"completed"` or `"error"` based on stream events
5. Uses `AbortController` for potential cancellation

The background analysis is consumed by `useBackgroundPolling` to update the chat UI when the user navigates to the session.
