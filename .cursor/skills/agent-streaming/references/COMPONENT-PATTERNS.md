# Component Patterns

Deep dive into the assistant UI components: auto-scroll, markdown rendering, tool call display, empty states, auto-message flow, and sidebar patterns.

## Page-Level Orchestration

`frontend/src/app/report/[id]/assistant/page.tsx` coordinates all concerns:

### Initialization sequence

```typescript
export default function AssistantPage({ params }: AssistantPageProps) {
  // 1. Parse route params
  const { id } = use(params);
  const reportId = parseInt(id, 10);

  // 2. URL state for session persistence
  const [sessionParam, setSessionParam] = useQueryState("session");

  // 3. Streaming hook
  const { messages, isStreaming, sendMessage, loadSession, cancelStream,
          clearMessages, setSessionId } = useAgentStream();

  // 4. Auto-message detection (returns true if active)
  const hasAutoMessage = useAutoMessage({ reportId, teamId: TEAM_ID, ... });

  // 5. Load existing session on mount (skip if auto-message)
  useEffect(() => {
    if (sessionParam && !hasAutoMessage) {
      setSessionId(sessionParam);
      loadSession(sessionParam);
      isFirstMessageRef.current = false;
    }
  }, []); // mount only

  // 6. Background polling for live updates
  useBackgroundPolling({ sessionId: sessionParam, analyses, loadSession });
}
```

### First message context

The first message in any session gets a context prefix:

```typescript
const handleSend = async (userMessage: string) => {
  const messageToSend = isFirstMessageRef.current
    ? `[Context: Analyzing dbt_run_id=${reportId}]\n\n${userMessage}`
    : userMessage;
  isFirstMessageRef.current = false;
  // ...
};
```

Track first-message state with a mutable ref: `const isFirstMessageRef = useRef(true);`

### Session creation on first send

```typescript
const effectiveSessionId = sessionParam ?? crypto.randomUUID();

if (!sessionParam) {
  setSessionId(effectiveSessionId);
  setSessionParam(effectiveSessionId);  // persist to URL
  createSessionReportMapping(effectiveSessionId, reportId).catch(console.warn);
}

await sendMessage(TEAM_ID, messageToSend, effectiveSessionId);

if (!sessionParam) {
  bumpRefresh();  // trigger sidebar re-fetch
}
```

### Layout structure

```typescript
<div className="flex flex-col h-screen">
  <header>...</header>
  <div className="flex flex-1 overflow-hidden">
    <AssistantSidebar ... />
    <main className="flex-1 overflow-hidden">
      <AssistantChat ... />
    </main>
  </div>
</div>
```

## AssistantChat (`frontend/src/components/assistant/assistant-chat.tsx`)

### Props

```typescript
interface AssistantChatProps {
  messages: ChatMessage[];
  isStreaming: boolean;
  reportId: number;
  onSend: (message: string) => void;
  onCancel: () => void;
}
```

### Auto-scroll logic

Uses a threshold-based approach with three refs:

```typescript
const SCROLL_THRESHOLD = 80; // px from bottom

const scrollRef = useRef<HTMLDivElement>(null);        // scroll container
const userScrolledUpRef = useRef(false);               // user manually scrolled
const prevMessageCountRef = useRef(messages.length);   // detect new messages
const [showScrollButton, setShowScrollButton] = useState(false);
```

**Scroll detection** (on every scroll event):
```typescript
const handleScroll = () => {
  const el = scrollRef.current;
  const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < SCROLL_THRESHOLD;
  userScrolledUpRef.current = !nearBottom;
  setShowScrollButton(!nearBottom);
};
```

**Auto-scroll behavior** (when messages change):
```typescript
useEffect(() => {
  const isNewMessage = messages.length > prevMessageCountRef.current;
  const lastMessage = messages[messages.length - 1];
  const isNewUserMessage = isNewMessage && lastMessage?.role === "user";
  prevMessageCountRef.current = messages.length;

  // Always scroll for user's own messages
  if (isNewUserMessage) {
    userScrolledUpRef.current = false;
    setShowScrollButton(false);
  }

  // Auto-scroll unless user manually scrolled up
  if (!userScrolledUpRef.current && scrollRef.current) {
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }
}, [messages]);
```

**"Follow stream" button**: Shows only when user scrolled up during active streaming:
```typescript
{showScrollButton && isStreaming && messages.length > 0 && (
  <button onClick={scrollToBottom}
    className="absolute bottom-3 left-1/2 -translate-x-1/2 ...">
    <ArrowDown /> Follow stream
  </button>
)}
```

### Empty state

When no messages exist, shows a welcome screen with suggestion buttons:

```typescript
{messages.length === 0 ? (
  <div className="flex flex-col items-center justify-center h-full">
    <MessageSquare className="h-8 w-8 text-primary" />
    <h3>dbt Assistant</h3>
    <p>Ask questions about your dbt run #{reportId}...</p>
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
      {DEFAULT_SUGGESTIONS.map(suggestion => (
        <button onClick={() => onSend(suggestion)} disabled={isStreaming}>
          {suggestion}
        </button>
      ))}
    </div>
  </div>
) : (
  // Message list...
)}
```

Default suggestions are defined in `frontend/src/lib/constants.ts`.

### Streaming indicator

Animated bouncing dots shown below messages during streaming:

```typescript
{isStreaming && (
  <div className="flex items-center gap-2 px-4 py-2 text-muted-foreground text-sm">
    <div className="flex gap-1">
      <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground
             animate-bounce [animation-delay:0ms]" />
      <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground
             animate-bounce [animation-delay:150ms]" />
      <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground
             animate-bounce [animation-delay:300ms]" />
    </div>
  </div>
)}
```

## AssistantMessage (`frontend/src/components/assistant/assistant-message.tsx`)

### Role-based layout

- **User messages**: Right-aligned, primary background, plain text
- **Agent messages**: Left-aligned, muted background, markdown rendered

```typescript
<div className={cn(
  "flex gap-3 px-4 py-4 w-full",
  isUser ? "justify-end" : "justify-start"
)}>
  {!isUser && <BotAvatar />}
  <div className={cn(
    "rounded-lg px-4 py-3",
    isUser ? "bg-primary text-primary-foreground max-w-[80%]"
           : "bg-muted flex-1 max-w-full",
    message.streamingError && "border border-destructive bg-destructive/10"
  )}>
    {/* Error indicator, tool calls, content */}
  </div>
  {isUser && <UserAvatar />}
</div>
```

### Markdown rendering

Agent messages use `react-markdown` with `remarkGfm`:

```typescript
import ReactMarkdown, { Components } from "react-markdown";
import remarkGfm from "remark-gfm";

// Module-level constants (avoid recreation)
const REMARK_PLUGINS = [remarkGfm];
const MARKDOWN_COMPONENTS: Components = {
  table: ({ children }) => (
    <div className="overflow-x-auto my-4 rounded-lg border">
      <table className="w-full text-sm">{children}</table>
    </div>
  ),
  pre: ({ children }) => (
    <pre className="bg-zinc-900 dark:bg-zinc-950 text-zinc-100 rounded-lg p-4 ...">
      {children}
    </pre>
  ),
  code: ({ children, className }) => {
    const isBlock = className?.includes("language-");
    if (isBlock) return <code className={cn(className, "text-sm")}>{children}</code>;
    return <code className="bg-muted rounded px-1.5 py-0.5 ...">{children}</code>;
  },
  // h1, h2, h3, p, a, strong, hr ...
};
```

User messages render as plain `<p>` with `whitespace-pre-wrap`.

### Tool call rendering

Tool calls are rendered above the content:

```typescript
{message.tool_calls && message.tool_calls.length > 0 && (
  <div className="mb-3">
    {message.tool_calls.map((tc, idx) => (
      <AssistantToolCall key={tc.tool_call_id || idx} toolCall={tc} />
    ))}
  </div>
)}
```

### Error indicator

When `streamingError` is true, shows a destructive border and error icon:

```typescript
{message.streamingError && (
  <div className="flex items-center gap-2 text-destructive text-sm mb-2">
    <AlertTriangle className="h-4 w-4" />
    <span>Error</span>
  </div>
)}
```

### Memoization

The component uses `memo` to prevent re-renders when props haven't changed:

```typescript
export const AssistantMessage = memo(function AssistantMessage({ message }) {
  // ...
});
```

## AssistantSidebar (`frontend/src/components/assistant/assistant-sidebar.tsx`)

### Props

```typescript
interface AssistantSidebarProps {
  teamId: string;
  reportId: number;
  currentSessionId: string | null;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  refreshKey: number;  // increment to trigger re-fetch
}
```

### Session fetching

Initial load and refresh:
```typescript
useEffect(() => {
  const data = await getAgentSessions(reportId, PAGE_SIZE, 0);
  setSessions(data.sessions);
  setTotal(data.total);
}, [teamId, reportId, refreshKey]);  // re-fetch on refreshKey change
```

Load more:
```typescript
const handleLoadMore = async () => {
  const data = await getAgentSessions(reportId, PAGE_SIZE, sessions.length);
  setSessions(prev => [...prev, ...data.sessions]);
};
```

### Session display

Each session shows:
- `MessageSquare` icon
- Session name (or truncated ID: `Session ${id.slice(0, 8)}`)
- Relative time (from `last_message_at` or `updated_at`)
- Delete button (appears on hover via `group-hover:opacity-100`)

Current session is highlighted with `bg-muted`.

### Delete handling

```typescript
const handleDelete = async (e, sessionId) => {
  e.stopPropagation();  // prevent selecting the session
  await deleteSession(sessionId);
  setSessions(prev => prev.filter(s => s.session_id !== sessionId));
  setTotal(prev => Math.max(0, prev - 1));
  if (currentSessionId === sessionId) onNewChat();  // start fresh
};
```

### Refresh pattern

The parent increments `refreshKey` to trigger re-fetch:

```typescript
// In the page component
const [refreshKey, setRefreshKey] = useState(0);
const bumpRefresh = useCallback(() => setRefreshKey(p => p + 1), []);

// After creating a new session:
bumpRefresh();

// Sidebar re-fetches when refreshKey changes
<AssistantSidebar refreshKey={refreshKey} ... />
```

## Auto-Message Flow (`frontend/src/hooks/use-auto-message.ts`)

Handles the "Ask assistant" button from the report page. When the assistant page loads with `?autoMessage=<encoded_message>`, this hook:

### Options

```typescript
interface UseAutoMessageOptions {
  reportId: number;
  teamId: string;
  searchParams: URLSearchParams;
  clearMessages: () => void;
  setSessionId: (id: string) => void;
  setSessionParam: (id: string | null) => Promise<URLSearchParams>;
  sendMessage: (teamId: string, msg: string, sessionId: string) => Promise<string | null>;
  onSessionCreated: () => void;
  isFirstMessageRef: React.MutableRefObject<boolean>;
}
```

### Flow

```typescript
export function useAutoMessage(opts): boolean {
  const sentRef = useRef(false);
  const autoMessage = searchParams.get("autoMessage");

  useEffect(() => {
    if (!autoMessage || sentRef.current) return;
    sentRef.current = true;  // prevent duplicate sends

    const decoded = decodeURIComponent(autoMessage);
    const newSessionId = crypto.randomUUID();

    // 1. Reset state
    clearMessages();
    setSessionId(newSessionId);
    setSessionParam(newSessionId);

    // 2. Clean URL (remove autoMessage, add session)
    const url = new URL(window.location.href);
    url.searchParams.delete("autoMessage");
    url.searchParams.set("session", newSessionId);
    window.history.replaceState({}, "", url.toString());

    // 3. Prepend context and send
    const messageToSend = `[Context: Analyzing dbt_run_id=${reportId}]\n\n${decoded}`;
    isFirstMessageRef.current = false;

    // 4. Map session to report
    createSessionReportMapping(newSessionId, reportId).catch(console.warn);

    // 5. Send and notify
    sendMessage(teamId, messageToSend, newSessionId).then(() => {
      onSessionCreated();  // triggers sidebar refresh
    });
  }, []); // mount only

  return !!autoMessage;  // true if auto-message detected
}
```

The return value tells the page component to skip normal session loading:

```typescript
const hasAutoMessage = useAutoMessage({ ... });

useEffect(() => {
  if (sessionParam && !hasAutoMessage) {
    loadSession(sessionParam);  // skip if auto-message is active
  }
}, []);
```

### Creating an "Ask assistant" link

From any page, link to the assistant with a pre-filled message:

```typescript
const message = "Summarize the failures in this run";
const encoded = encodeURIComponent(message);
const url = `/report/${reportId}/assistant?autoMessage=${encoded}`;

<Link href={url}>Ask assistant</Link>
```

## Input Component

`AssistantInput` handles the text input area with send/cancel:

```typescript
interface AssistantInputProps {
  onSend: (message: string) => void;
  onCancel: () => void;
  isStreaming: boolean;
}
```

- Shows a send button when not streaming
- Shows a cancel button when streaming
- Supports Enter to send (Shift+Enter for newline)
- Has a maximum textarea height (`MAX_TEXTAREA_HEIGHT` from constants)

## Component Hierarchy

```
AssistantPage
  |
  +-- AssistantSidebar          (session list with pagination)
  |     +-- SessionItem[]       (individual session entries)
  |
  +-- AssistantChat             (main chat area)
        +-- EmptyState          (welcome screen + suggestions)
        +-- AssistantMessage[]  (individual messages)
        |     +-- AssistantToolCall[]  (tool call displays)
        |     +-- ReactMarkdown       (agent content)
        +-- StreamingIndicator  (bouncing dots)
        +-- FollowStreamButton  (scroll-to-bottom)
        +-- AssistantInput      (text input + send/cancel)
```
