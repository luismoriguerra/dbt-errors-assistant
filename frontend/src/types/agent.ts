/**
 * TypeScript interfaces for AgentOS streaming API
 * Supports both Agent and Team run events.
 */

export interface ToolCall {
  role: string;
  content: string | null;
  tool_call_id: string;
  tool_name: string;
  tool_args: Record<string, unknown>;
  tool_call_error: boolean;
  metrics?: { time: number };
  created_at: number;
  completed?: boolean;
  /** Which member agent made this tool call (populated in Team runs) */
  agent_name?: string;
}

export interface ChatMessage {
  role: "user" | "agent";
  content: string;
  tool_calls?: ToolCall[];
  streamingError?: boolean;
  created_at: number;
}

export interface SessionEntry {
  session_id: string;
  session_name: string;
  created_at: string | number;
  updated_at?: string | number;
  last_message_at?: string | number;
}

export interface PaginatedSessions {
  sessions: SessionEntry[];
  total: number;
}

/** Agent-level run events */
export enum RunEvent {
  RunStarted = "RunStarted",
  RunContent = "RunContent",
  RunCompleted = "RunCompleted",
  RunError = "RunError",
  ToolCallStarted = "ToolCallStarted",
  ToolCallCompleted = "ToolCallCompleted",
  ReasoningStarted = "ReasoningStarted",
  ReasoningStep = "ReasoningStep",
  ReasoningCompleted = "ReasoningCompleted",
}

/** Team-level run events (Supervisor pattern) */
export enum TeamRunEvent {
  TeamRunStarted = "TeamRunStarted",
  TeamRunContent = "TeamRunContent",
  TeamRunContentCompleted = "TeamRunContentCompleted",
  TeamRunCompleted = "TeamRunCompleted",
  TeamRunError = "TeamRunError",
  TeamToolCallStarted = "TeamToolCallStarted",
  TeamToolCallCompleted = "TeamToolCallCompleted",
  TeamReasoningStarted = "TeamReasoningStarted",
  TeamReasoningStep = "TeamReasoningStep",
  TeamReasoningCompleted = "TeamReasoningCompleted",
  TeamMemoryUpdateStarted = "TeamMemoryUpdateStarted",
  TeamMemoryUpdateCompleted = "TeamMemoryUpdateCompleted",
}

export interface RunResponse {
  content?: string | Record<string, unknown>;
  content_type?: string;
  event: RunEvent | TeamRunEvent;
  session_id?: string;
  run_id?: string;
  agent_id?: string;
  /** Agent name from member runs in team delegation */
  agent_name?: string;
  tool?: ToolCall;
  tools?: ToolCall[];
  created_at: number;
  extra_data?: Record<string, unknown>;
  /** Member responses included in team events */
  member_responses?: Array<{
    agent_name?: string;
    content?: string;
    tools?: ToolCall[];
  }>;
}

export interface AgentDetails {
  agent_id: string;
  name?: string;
  db_id?: string;
  model?: { provider?: string; name?: string; id?: string };
}
