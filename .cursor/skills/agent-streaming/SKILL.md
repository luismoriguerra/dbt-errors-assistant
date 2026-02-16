---
name: agent-streaming
description: "Build and integrate agent streaming UIs with useAgentStream, manage sessions and runs, compose assistant chat experiences with SSE streaming, tool calls, and session persistence. Use when creating chat interfaces, wiring up streaming hooks, managing agent sessions, handling SSE events, or building assistant pages."
---

# Agent Streaming

Build assistant chat UIs powered by AgentOS team/agent streaming. This skill covers the `useAgentStream` hook, SSE event processing, session/run management, and component integration patterns.

## Quick Start

Wire up a streaming assistant page in three steps:

### 1. Use the hook

```typescript
import { useAgentStream } from "@/hooks/use-agent-stream";

const {
  messages,       // ChatMessage[] -- current conversation
  isStreaming,    // boolean -- stream in progress
  sessionId,     // string | null -- current session
  streamingError, // string | null -- last error
  sendMessage,   // (teamId, message, sessionId?) => Promise<string | null>
  loadSession,   // (sessionId) => Promise<void>
  cancelStream,  // () => void
  clearMessages, // () => void
  setSessionId,  // (id: string) => void
} = useAgentStream();
```

### 2. Send messages with session management

```typescript
const handleSend = async (userMessage: string) => {
  const effectiveSessionId = sessionParam ?? crypto.randomUUID();

  if (!sessionParam) {
    setSessionId(effectiveSessionId);
    setSessionParam(effectiveSessionId);  // persist in URL via nuqs
    createSessionReportMapping(effectiveSessionId, reportId).catch(console.warn);
  }

  await sendMessage(TEAM_ID, messageToSend, effectiveSessionId);
};
```

### 3. Render the chat

```typescript
<AssistantChat
  messages={messages}
  isStreaming={isStreaming}
  reportId={reportId}
  onSend={handleSend}
  onCancel={cancelStream}
/>
```

Reference implementation: `frontend/src/app/report/[id]/assistant/page.tsx`

## Architecture Overview

```
User Input
  |
  v
useAgentStream.sendMessage()
  |
  +-> prepareForSend()         -- adds user msg + empty agent placeholder
  |
  +-> streamTeamRun()          -- POST /teams/{teamId}/runs (FormData)
  |     |
  |     v
  |   parseSSEStream()         -- decode ReadableStream, yield RunResponse
  |     |
  |     v
  +-> processTeamStream()      -- route events, accumulate content, throttle
        |
        +-> updateAgent()      -- immutably update last agent message
        +-> onSessionId()      -- capture session ID from stream
        +-> onError()          -- handle error events
```

### Key files

| File | Purpose |
|------|---------|
| `frontend/src/hooks/use-agent-stream.ts` | Orchestrator hook (composes state + stream processing) |
| `frontend/src/hooks/use-message-state.ts` | Message array state management |
| `frontend/src/hooks/use-stream-processor.ts` | SSE event routing and content accumulation |
| `frontend/src/lib/stream-client.ts` | HTTP client -- POST + async generator |
| `frontend/src/lib/sse-parser.ts` | Raw SSE stream parser (TextDecoder + line splitting) |
| `frontend/src/lib/agent-events.ts` | Event type matchers (agent vs team) |
| `frontend/src/lib/tool-call-utils.ts` | Tool call dedup, message helpers |
| `frontend/src/types/agent.ts` | All TypeScript types/enums |

### Event types

Agent-level events (`RunEvent`): `RunStarted`, `RunContent`, `RunCompleted`, `RunError`, `ToolCallStarted`, `ToolCallCompleted`, `ReasoningStarted`, `ReasoningStep`, `ReasoningCompleted`

Team-level events (`TeamRunEvent`): `TeamRunStarted`, `TeamRunContent`, `TeamRunContentCompleted`, `TeamRunCompleted`, `TeamRunError`, `TeamToolCallStarted`, `TeamToolCallCompleted`, `TeamReasoningStarted`, `TeamReasoningStep`, `TeamReasoningCompleted`, `TeamMemoryUpdateStarted`, `TeamMemoryUpdateCompleted`

Use `isAgentEvent("run_started", event)` to match either agent or team variant. Use `isTeamRunContent(event)` / `isMemberRunContent(event)` for granular team vs member matching.

### Content throttling

Content updates are throttled to 50ms (`CONTENT_FLUSH_MS`) to reduce React re-renders. The stream processor accumulates content locally and flushes to React state at most once per interval.

See [references/STREAMING-ARCHITECTURE.md](references/STREAMING-ARCHITECTURE.md) for full details.

## Session Management

### Session lifecycle

1. **Creation**: Generate UUID via `crypto.randomUUID()`, store in URL via `nuqs` (`useQueryState("session")`)
2. **Mapping**: Call `createSessionReportMapping(sessionId, reportId)` to link session to a report
3. **Usage**: Pass `sessionId` to `sendMessage()` -- AgentOS tracks runs per session
4. **Loading**: Call `loadSession(sessionId)` to fetch previous runs from `GET /api/sessions/{id}/runs`
5. **Listing**: Call `getAgentSessions(reportId, limit, offset)` to list sessions for a report
6. **Deletion**: Call `deleteSession(sessionId)` to remove from AgentOS

### URL persistence pattern

```typescript
import { useQueryState } from "nuqs";
const [sessionParam, setSessionParam] = useQueryState("session");

// Create new session
const newId = crypto.randomUUID();
setSessionParam(newId);

// Clear session (new chat)
setSessionParam(null);
```

### API endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/teams/{teamId}/runs` | Send message and stream response |
| `GET` | `/api/sessions/{sessionId}/runs` | Fetch runs/messages for a session |
| `GET` | `/api/report-sessions/{reportId}` | List sessions for a report (paginated) |
| `POST` | `/api/report-sessions` | Create session-report mapping |
| `DELETE` | `/sessions/{sessionId}` | Delete a session |

### Loading a previous session

```typescript
const handleSelectSession = async (selectedSessionId: string) => {
  setSessionParam(selectedSessionId);  // URL
  setSessionId(selectedSessionId);      // hook state
  await loadSession(selectedSessionId); // fetch messages
};
```

See [references/SESSION-MANAGEMENT.md](references/SESSION-MANAGEMENT.md) for backend details.

## Run Management

Each user message creates a **run** within a session. Team sessions produce:
- **Team-level runs**: Have `team_id`, contain the team leader's response
- **Member runs**: Have `parent_run_id`, contain individual agent work

The backend merges member tool calls into parent team runs before returning them. The frontend sees only team-level runs with all tools tagged by `agent_name`.

### Core types

```typescript
interface ChatMessage {
  role: "user" | "agent";
  content: string;
  tool_calls?: ToolCall[];
  streamingError?: boolean;
  created_at: number;
}

interface ToolCall {
  tool_call_id: string;
  tool_name: string;
  tool_args: Record<string, unknown>;
  content: string | null;       // tool result
  completed?: boolean;
  agent_name?: string;          // which member agent (team runs)
  tool_call_error: boolean;
  metrics?: { time: number };
}
```

## Component Integration

### Page orchestration pattern

The assistant page coordinates all concerns:

```typescript
// 1. Stream hook
const { messages, isStreaming, sendMessage, loadSession, ... } = useAgentStream();

// 2. URL state
const [sessionParam, setSessionParam] = useQueryState("session");

// 3. Auto-message (from "Ask assistant" button)
const hasAutoMessage = useAutoMessage({ reportId, teamId, ... });

// 4. Load session on mount (skip if auto-message)
useEffect(() => {
  if (sessionParam && !hasAutoMessage) {
    loadSession(sessionParam);
  }
}, []);

// 5. Background polling
useBackgroundPolling({ sessionId: sessionParam, analyses, loadSession });

// 6. Layout: Sidebar + Chat
<AssistantSidebar onNewChat={...} onSelectSession={...} refreshKey={refreshKey} />
<AssistantChat messages={messages} isStreaming={isStreaming} onSend={handleSend} />
```

### Sidebar

`AssistantSidebar` lists sessions with pagination, highlights the current session, and supports delete. It re-fetches when `refreshKey` increments (after new session creation).

### Auto-message flow

`useAutoMessage` handles the "Ask assistant" button: detects `?autoMessage=` query param, creates a new session, prepends context, sends the message, and cleans the URL.

See [references/COMPONENT-PATTERNS.md](references/COMPONENT-PATTERNS.md) for UI details.

## Anti-Patterns

| Do NOT | Do Instead |
|--------|------------|
| Call `sendMessage` without a `teamId` | Always pass a valid team ID constant |
| Forget `createSessionReportMapping` after first message | Map session to report immediately on creation |
| Store session ID only in React state | Persist in URL via `nuqs` for refresh survival |
| Re-render on every SSE chunk | Use throttling (50ms flush interval) |
| Skip context on first message | Prepend `[Context: Analyzing dbt_run_id=${reportId}]` |
| Reference `delegate_task_to_member` tool calls | Filter them out -- they are internal delegation |
| Use `fetch` directly for streaming | Use `streamTeamRun` which handles FormData + SSE parsing |
| Forget to handle `AbortError` | Silently ignore it (user cancellation) |
