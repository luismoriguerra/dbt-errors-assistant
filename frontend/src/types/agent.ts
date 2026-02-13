/**
 * TypeScript interfaces for AgentOS streaming API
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
}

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

export interface RunResponse {
  content?: string | Record<string, unknown>;
  content_type?: string;
  event: RunEvent;
  session_id?: string;
  run_id?: string;
  agent_id?: string;
  tool?: ToolCall;
  tools?: ToolCall[];
  created_at: number;
  extra_data?: Record<string, unknown>;
}

export interface AgentDetails {
  agent_id: string;
  name?: string;
  db_id?: string;
  model?: { provider?: string; name?: string; id?: string };
}
