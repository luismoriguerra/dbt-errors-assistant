"use client";

import { useState, useCallback, useRef } from "react";
import { API_BASE_URL } from "@/lib/constants";
import type { ToolCall, ChatMessage, RunResponse } from "@/types/agent";
import { RunEvent, TeamRunEvent } from "@/types/agent";

// Re-export types for consumers
export type { ToolCall, ChatMessage, SessionEntry } from "@/types/agent";
export { RunEvent, TeamRunEvent } from "@/types/agent";

// ---------------------------------------------------------------------------
// Tool call deduplication helpers
// ---------------------------------------------------------------------------

function processToolCall(
  toolCall: ToolCall,
  prevToolCalls: ToolCall[] = []
): ToolCall[] {
  const toolCallId =
    toolCall.tool_call_id ||
    `${toolCall.tool_name}-${toolCall.created_at}`;

  const existingIndex = prevToolCalls.findIndex(
    (tc) =>
      (tc.tool_call_id && tc.tool_call_id === toolCall.tool_call_id) ||
      (!tc.tool_call_id &&
        `${tc.tool_name}-${tc.created_at}` === toolCallId)
  );

  if (existingIndex >= 0) {
    const updated = [...prevToolCalls];
    updated[existingIndex] = { ...updated[existingIndex], ...toolCall };
    return updated;
  }
  return [...prevToolCalls, toolCall];
}

function processChunkToolCalls(
  chunk: RunResponse,
  existing: ToolCall[] = []
): ToolCall[] {
  let updated = [...existing];

  // Attach agent_name from the chunk to each tool call
  const agentName = chunk.agent_name;

  if (chunk.tool) {
    const tc = agentName ? { ...chunk.tool, agent_name: agentName } : chunk.tool;
    updated = processToolCall(tc, updated);
  }
  if (chunk.tools?.length) {
    for (const t of chunk.tools) {
      const tc = agentName ? { ...t, agent_name: agentName } : t;
      updated = processToolCall(tc, updated);
    }
  }
  return updated;
}

// ---------------------------------------------------------------------------
// Immutable state update helper
// ---------------------------------------------------------------------------

function updateLastAgentMessage(
  prev: ChatMessage[],
  updater: (msg: ChatMessage) => ChatMessage
): ChatMessage[] {
  if (prev.length === 0) return prev;
  const last = prev[prev.length - 1];
  if (last?.role !== "agent") return prev;
  const updated = prev.slice(0, -1);
  updated.push(updater(last));
  return updated;
}

// ---------------------------------------------------------------------------
// Event mapping helpers
// ---------------------------------------------------------------------------

/** Check if a chunk event is a "run started" event (agent or team) */
function isRunStarted(event: string): boolean {
  return event === RunEvent.RunStarted || event === TeamRunEvent.TeamRunStarted;
}

/** Check if a chunk event is a "run content" event (agent or team) */
function isRunContent(event: string): boolean {
  return event === RunEvent.RunContent || event === TeamRunEvent.TeamRunContent;
}

/** Check if a chunk event is a "tool call started" event (agent or team) */
function isToolCallStarted(event: string): boolean {
  return event === RunEvent.ToolCallStarted || event === TeamRunEvent.TeamToolCallStarted;
}

/** Check if a chunk event is a "tool call completed" event (agent or team) */
function isToolCallCompleted(event: string): boolean {
  return event === RunEvent.ToolCallCompleted || event === TeamRunEvent.TeamToolCallCompleted;
}

/** Check if a chunk event is a "run completed" event (agent or team) */
function isRunCompleted(event: string): boolean {
  return event === RunEvent.RunCompleted || event === TeamRunEvent.TeamRunCompleted;
}

/** Check if a chunk event is a "run error" event (agent or team) */
function isRunError(event: string): boolean {
  return event === RunEvent.RunError || event === TeamRunEvent.TeamRunError;
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useAgentStream() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [streamingError, setStreamingError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  /** Load messages from a previous session */
  const loadSession = useCallback(
    async (agentSessionId: string, _teamId: string) => {
      setSessionId(agentSessionId);
      setMessages([]);
      setStreamingError(null);

      try {
        // Fetch session runs from our backend (bypassing AgentOS API which returns 404 for team sessions)
        const url = `${API_BASE_URL}/api/sessions/${agentSessionId}/runs`;
        const res = await fetch(url);
        if (!res.ok) return;

        const data = await res.json();

        // data is an array of run objects from the database
        // Each run has: input.input_content (user message), content (agent response), tools (tool calls)
        const loaded: ChatMessage[] = [];
        if (Array.isArray(data)) {
          for (const run of data) {
            // User message - database stores it in input.input_content
            const userInput = run.input?.input_content || run.run_input;
            if (userInput) {
              // created_at in DB is Unix timestamp (seconds)
              const createdAt = run.created_at || Date.now() / 1000;
              loaded.push({
                role: "user",
                content: userInput,
                created_at: createdAt,
              });
            }

            // Agent response
            if (run.content) {
              const createdAt = run.created_at || Date.now() / 1000;

              // Convert tools array to ToolCall format
              const toolCalls: ToolCall[] = (run.tools || []).map(
                (tool: {
                  tool_call_id?: string;
                  tool_name?: string;
                  tool_args?: Record<string, string>;
                  result?: string;
                  tool_call_error?: boolean;
                  created_at?: number;
                  metrics?: { time?: number };
                  agent_name?: string;
                }) => ({
                  role: "tool",
                  content: tool.result || null,
                  tool_call_id: tool.tool_call_id || "",
                  tool_name: tool.tool_name || "",
                  tool_args: tool.tool_args || {},
                  tool_call_error: tool.tool_call_error || false,
                  metrics: tool.metrics,
                  created_at: tool.created_at || createdAt,
                  completed: true, // Historical tool calls are always completed
                  agent_name: tool.agent_name,
                })
              );

              loaded.push({
                role: "agent",
                content:
                  typeof run.content === "string"
                    ? run.content
                    : JSON.stringify(run.content),
                tool_calls: toolCalls.length > 0 ? toolCalls : undefined,
                created_at: createdAt,
              });
            }
          }
        }
        setMessages(loaded);
      } catch {
        // Silently fail — session may not exist yet
      }
    },
    []
  );

  /** Send a message and stream the response */
  const sendMessage = useCallback(
    async (
      teamId: string,
      userMessage: string,
      existingSessionId?: string | null
    ) => {
      setIsStreaming(true);
      setStreamingError(null);

      // Remove previous failed exchange if any
      setMessages((prev) => {
        if (prev.length >= 2) {
          const last = prev[prev.length - 1];
          const secondLast = prev[prev.length - 2];
          if (
            last.role === "agent" &&
            last.streamingError &&
            secondLast.role === "user"
          ) {
            return prev.slice(0, -2);
          }
        }
        return prev;
      });

      // Add user message
      const userMsg: ChatMessage = {
        role: "user",
        content: userMessage,
        created_at: Date.now() / 1000,
      };

      // Add empty agent placeholder
      const agentMsg: ChatMessage = {
        role: "agent",
        content: "",
        created_at: Date.now() / 1000,
      };

      setMessages((prev) => [...prev, userMsg, agentMsg]);

      // Build FormData request
      const formData = new FormData();
      formData.append("message", userMessage);
      formData.append("stream", "true");
      formData.append(
        "session_id",
        existingSessionId || sessionId || ""
      );

      const controller = new AbortController();
      abortRef.current = controller;

      let lastContent = "";
      let newSessionId = existingSessionId || sessionId;

      try {
        // POST to team runs endpoint
        const response = await fetch(
          `${API_BASE_URL}/teams/${teamId}/runs`,
          {
            method: "POST",
            body: formData,
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(`Team returned ${response.status}`);
        }

        const reader = response.body?.getReader();
        if (!reader) throw new Error("No response body");

        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed) continue;

            // SSE format: "data: {...json...}"
            // Skip "event:" lines and extract JSON from "data:" lines
            if (trimmed.startsWith("event:")) continue;
            
            let jsonStr = trimmed;
            if (trimmed.startsWith("data:")) {
              jsonStr = trimmed.slice(5).trim();
            }
            
            if (!jsonStr) continue;

            let chunk: RunResponse;
            try {
              chunk = JSON.parse(jsonStr);
            } catch {
              continue;
            }

            // --- RunStarted / TeamRunStarted ---
            if (isRunStarted(chunk.event)) {
              if (chunk.session_id) {
                newSessionId = chunk.session_id;
                setSessionId(chunk.session_id);
              }
            }

            // --- RunContent / TeamRunContent ---
            if (isRunContent(chunk.event)) {
              setMessages((prev) =>
                updateLastAgentMessage(prev, (msg) => {
                  let content = msg.content;
                  if (typeof chunk.content === "string") {
                    const uniqueContent = chunk.content.slice(
                      lastContent.length
                    );
                    content += uniqueContent;
                    lastContent = chunk.content;
                  } else if (chunk.content !== null && chunk.content !== undefined) {
                    content += JSON.stringify(chunk.content);
                  }
                  return {
                    ...msg,
                    content,
                    tool_calls: processChunkToolCalls(
                      chunk,
                      msg.tool_calls
                    ),
                  };
                })
              );
            }

            // --- ToolCallStarted / TeamToolCallStarted ---
            if (isToolCallStarted(chunk.event)) {
              setMessages((prev) =>
                updateLastAgentMessage(prev, (msg) => ({
                  ...msg,
                  tool_calls: processChunkToolCalls(
                    chunk,
                    msg.tool_calls
                  ),
                }))
              );
            }

            // --- ToolCallCompleted / TeamToolCallCompleted ---
            if (isToolCallCompleted(chunk.event)) {
              // Mark tools as completed before processing
              if (chunk.tool) {
                chunk.tool = { ...chunk.tool, completed: true };
              }
              if (chunk.tools) {
                chunk.tools = chunk.tools.map((tc) => ({
                  ...tc,
                  completed: true,
                }));
              }
              setMessages((prev) =>
                updateLastAgentMessage(prev, (msg) => ({
                  ...msg,
                  tool_calls: processChunkToolCalls(
                    chunk,
                    msg.tool_calls
                  ),
                }))
              );
            }

            // --- RunCompleted / TeamRunCompleted ---
            if (isRunCompleted(chunk.event)) {
              setMessages((prev) =>
                updateLastAgentMessage(prev, (msg) => {
                  let content = msg.content;
                  if (typeof chunk.content === "string") {
                    content = chunk.content;
                  } else if (chunk.content) {
                    content = JSON.stringify(chunk.content);
                  }
                  let toolCalls = processChunkToolCalls(
                    chunk,
                    msg.tool_calls
                  );
                  // Mark all tool calls as completed when run finishes
                  if (toolCalls) {
                    toolCalls = toolCalls.map((tc) => ({
                      ...tc,
                      completed: true,
                    }));
                  }
                  return {
                    ...msg,
                    content,
                    tool_calls: toolCalls,
                    created_at: chunk.created_at ?? msg.created_at,
                  };
                })
              );
            }

            // --- RunError / TeamRunError ---
            if (isRunError(chunk.event)) {
              const errorContent =
                typeof chunk.content === "string"
                  ? chunk.content
                  : "Error during run";
              setStreamingError(errorContent);
              setMessages((prev) =>
                updateLastAgentMessage(prev, (msg) => ({
                  ...msg,
                  streamingError: true,
                  content: errorContent,
                }))
              );
            }
          }
        }
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          const errorMsg =
            err instanceof Error ? err.message : "Stream failed";
          setStreamingError(errorMsg);
          setMessages((prev) =>
            updateLastAgentMessage(prev, (msg) => ({
              ...msg,
              streamingError: true,
              content: errorMsg,
            }))
          );
        }
      } finally {
        setIsStreaming(false);
        abortRef.current = null;
      }

      return newSessionId;
    },
    [sessionId]
  );

  /** Cancel an in-flight stream */
  const cancelStream = useCallback(() => {
    abortRef.current?.abort();
    setIsStreaming(false);
  }, []);

  /** Clear messages and start fresh */
  const clearMessages = useCallback(() => {
    setMessages([]);
    setSessionId(null);
    setStreamingError(null);
  }, []);

  return {
    messages,
    isStreaming,
    sessionId,
    streamingError,
    sendMessage,
    loadSession,
    cancelStream,
    clearMessages,
    setSessionId,
  };
}
