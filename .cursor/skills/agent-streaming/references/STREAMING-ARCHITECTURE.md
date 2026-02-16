# Streaming Architecture

Deep dive into the SSE streaming pipeline: event types, stream processing, tool call handling, error patterns, and cancellation.

## SSE Stream Pipeline

### 1. Stream Client (`frontend/src/lib/stream-client.ts`)

The `streamTeamRun` async generator sends a message and yields parsed SSE chunks:

```typescript
export interface StreamTeamRunOptions {
  teamId: string;
  message: string;
  sessionId: string;
  signal?: AbortSignal;  // for cancellation
}

export async function* streamTeamRun(opts): AsyncGenerator<RunResponse> {
  const formData = new FormData();
  formData.append("message", opts.message);
  formData.append("stream", "true");
  formData.append("session_id", opts.sessionId);

  const response = await fetch(`${API_BASE_URL}/teams/${opts.teamId}/runs`, {
    method: "POST",
    body: formData,
    signal: opts.signal,
  });

  if (!response.ok) throw new Error(`Team returned ${response.status}`);
  if (!response.body) throw new Error("No response body");

  yield* parseSSEStream(response.body);
}
```

Key points:
- Uses `FormData` (not JSON) for the request body
- The `stream: "true"` field enables SSE streaming
- Passes `AbortSignal` for cancellation support
- Yields `RunResponse` objects parsed from the SSE stream

### 2. SSE Parser (`frontend/src/lib/sse-parser.ts`)

Transforms a raw `ReadableStream<Uint8Array>` into an async iterator of `RunResponse` objects:

```typescript
export async function* parseSSEStream(
  stream: ReadableStream<Uint8Array>
): AsyncGenerator<RunResponse> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";  // keep incomplete last line

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith("event:")) continue;

      let jsonStr = trimmed;
      if (trimmed.startsWith("data:")) jsonStr = trimmed.slice(5).trim();
      if (!jsonStr) continue;

      try {
        yield JSON.parse(jsonStr) as RunResponse;
      } catch {
        continue;  // skip malformed JSON
      }
    }
  }
  reader.releaseLock();
}
```

Parsing rules:
- Lines are buffered and split on `\n`
- `event:` lines are skipped (only `data:` lines carry payload)
- Supports both `data:` prefixed and bare JSON lines
- Malformed JSON is silently skipped
- Incomplete lines are kept in the buffer until more data arrives

## Event Types

### RunEvent (Agent-level)

| Event | Description |
|-------|-------------|
| `RunStarted` | Agent run begins, contains `session_id` |
| `RunContent` | Content chunk from a member agent |
| `RunCompleted` | Member agent run finished |
| `RunError` | Agent-level error |
| `ToolCallStarted` | Tool invocation begins |
| `ToolCallCompleted` | Tool invocation finished (has result) |
| `ReasoningStarted` | Agent started reasoning |
| `ReasoningStep` | Intermediate reasoning step |
| `ReasoningCompleted` | Reasoning finished |

### TeamRunEvent (Team-level)

| Event | Description |
|-------|-------------|
| `TeamRunStarted` | Team run begins, contains `session_id` |
| `TeamRunContent` | Content from team leader (shown to user) |
| `TeamRunContentCompleted` | Team content stream done |
| `TeamRunCompleted` | Entire team run finished |
| `TeamRunError` | Team-level error |
| `TeamToolCallStarted` | Team tool invocation begins |
| `TeamToolCallCompleted` | Team tool invocation finished |
| `TeamReasoningStarted` | Team reasoning begins |
| `TeamReasoningStep` | Team reasoning step |
| `TeamReasoningCompleted` | Team reasoning finished |
| `TeamMemoryUpdateStarted` | Memory update in progress |
| `TeamMemoryUpdateCompleted` | Memory update finished |

### Event Matching (`frontend/src/lib/agent-events.ts`)

Combined matchers handle both agent and team variants:

```typescript
// Match either RunStarted or TeamRunStarted
isAgentEvent("run_started", chunk.event)

// Match either ToolCallStarted or TeamToolCallStarted
isAgentEvent("tool_call_started", chunk.event)
```

Available combined keys: `run_started`, `run_content`, `tool_call_started`, `tool_call_completed`, `run_completed`, `run_error`

Granular matchers distinguish team-leader from member events:

```typescript
isTeamRunContent(event)      // only TeamRunContent (leader content)
isMemberRunContent(event)    // only RunContent (member content)
isTeamRunCompleted(event)    // only TeamRunCompleted
isMemberRunCompleted(event)  // only RunCompleted
```

## Stream Processor (`frontend/src/hooks/use-stream-processor.ts`)

### Callback Interface

```typescript
export interface StreamProcessorCallbacks {
  updateAgent: (updater: (msg: ChatMessage) => ChatMessage) => void;
  onSessionId: (sessionId: string) => void;
  onError: (message: string) => void;
}
```

### Content Accumulation

Content is tracked per agent using a `Map<string, string>`:

```typescript
const lastContentByAgent = new Map<string, string>();
let localContent = "";
```

For each `TeamRunContent` event:
1. Get the agent key (`chunk.agent_name || "__default__"`)
2. Compare with previous content for that agent
3. If new content starts with previous content, append only the delta
4. If content is different, append the full new content
5. Update the per-agent tracking map

This handles both **incremental** content (where each chunk includes all previous content) and **full replacement** content.

Non-string content is converted to JSON via `JSON.stringify()`.

### Throttled Flushing

```typescript
const CONTENT_FLUSH_MS = 50;

const throttledFlush = () => {
  const now = performance.now();
  if (now - lastFlushAt >= CONTENT_FLUSH_MS) {
    lastFlushAt = now;
    flush();  // updates React state
  } else {
    hasPending = true;  // will flush on next opportunity
  }
};
```

A final flush after the loop catches anything in the last throttle window:
```typescript
if (hasPending) flush();
```

### Event Routing Summary

| Event | Action |
|-------|--------|
| `run_started` (agent or team) | Extract `session_id`, call `onSessionId` |
| `TeamRunContent` | Accumulate content, process tool calls, throttled flush |
| `RunContent` (member) | Process tool calls only (content ignored) |
| `tool_call_started` | Add tool call (skip `delegate_task_to_member`), immediate flush |
| `tool_call_completed` | Mark tool as completed, immediate flush |
| `TeamRunCompleted` | Final content + mark all tools completed, filter delegation tools, reset accumulators |
| `RunCompleted` (member) | Mark member tools completed, flush |
| `run_error` (agent or team) | Call `onError` with error content |

## Tool Call Processing (`frontend/src/lib/tool-call-utils.ts`)

### Deduplication

`processToolCall` upserts a tool call by ID:

```typescript
function processToolCall(toolCall: ToolCall, prevToolCalls: ToolCall[]): ToolCall[]
```

- Matches by `tool_call_id` first
- Falls back to `${tool_name}-${created_at}` composite key
- If found, merges fields into existing entry
- If not found, appends to array

### Chunk Processing

`processChunkToolCalls` processes all tools from a `RunResponse`:

```typescript
function processChunkToolCalls(chunk: RunResponse, existing: ToolCall[]): ToolCall[]
```

- Handles both `chunk.tool` (single) and `chunk.tools` (array)
- Attaches `agent_name` from the chunk to each tool call

### Completion Marking

`markChunkToolsCompleted` sets `completed: true` on all tools in a chunk before processing:

```typescript
function markChunkToolsCompleted(chunk: RunResponse): RunResponse
```

### Message Update Helper

`updateLastAgentMessage` immutably updates the last agent message in the array:

```typescript
function updateLastAgentMessage(
  prev: ChatMessage[],
  updater: (msg: ChatMessage) => ChatMessage
): ChatMessage[]
```

Returns the array unchanged if the last message is not an agent message.

## Error Handling

### Network errors

Caught in `sendMessage` try/catch:

```typescript
try {
  await processTeamStream(chunks, callbacks);
} catch (err) {
  if ((err as Error).name !== "AbortError") {
    setError(errorMsg);  // updates last agent message with error
  }
}
```

`AbortError` is silently ignored (user cancellation).

### Stream errors

`run_error` events from the SSE stream trigger the `onError` callback:

```typescript
if (isAgentEvent("run_error", chunk.event)) {
  const errorContent =
    typeof chunk.content === "string" ? chunk.content : "Error during run";
  onError(errorContent);
}
```

### Error display

`setError` in `useMessageState` marks the last agent message with `streamingError: true` and sets the error content:

```typescript
setMessages((prev) =>
  updateLastAgentMessage(prev, (msg) => ({
    ...msg,
    streamingError: true,
    content: errorMsg,
  }))
);
```

### Error recovery

`prepareForSend` removes a previous failed exchange before adding the new message:

```typescript
if (last.role === "agent" && last.streamingError && secondLast.role === "user") {
  return prev.slice(0, -2);  // remove failed user + agent pair
}
```

## Cancellation

Cancellation uses `AbortController`:

```typescript
// In sendMessage
const controller = new AbortController();
abortRef.current = controller;

streamTeamRun({ ..., signal: controller.signal });

// In cancelStream
const cancelStream = () => {
  abortRef.current?.abort();
  setIsStreaming(false);
};
```

The signal is passed through to `fetch()`, which aborts the HTTP request and stops the `ReadableStream` reader. The `AbortError` is caught and silently ignored.

## RunResponse Structure

```typescript
interface RunResponse {
  content?: string | Record<string, unknown>;
  content_type?: string;
  event: RunEvent | TeamRunEvent;
  session_id?: string;
  run_id?: string;
  agent_id?: string;
  agent_name?: string;
  tool?: ToolCall;
  tools?: ToolCall[];
  created_at: number;
  extra_data?: Record<string, unknown>;
  member_responses?: Array<{
    agent_name?: string;
    content?: string;
    tools?: ToolCall[];
  }>;
}
```
