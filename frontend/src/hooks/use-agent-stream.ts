"use client";

import { useState, useCallback, useRef } from "react";

// ---------------------------------------------------------------------------
// Types aligned with AgentOS RunResponse stream
// ---------------------------------------------------------------------------

export interface ToolCall {
  role: string;
  content: string | null;
  tool_call_id: string;
  tool_name: string;
  tool_args: Record<string, string>;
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
  created_at: number;
  updated_at?: number;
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

interface RunResponse {
  content?: string | object;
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

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:7777";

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
  if (chunk.tool) updated = processToolCall(chunk.tool, updated);
  if (chunk.tools?.length) {
    for (const tc of chunk.tools) {
      updated = processToolCall(tc, updated);
    }
  }
  return updated;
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
    async (agentSessionId: string, agentId: string) => {
      setSessionId(agentSessionId);
      setMessages([]);
      setStreamingError(null);

      try {
        // Fetch session runs from AgentOS
        const res = await fetch(
          `${API_BASE_URL}/sessions/${agentSessionId}/runs?agent_id=${agentId}`
        );
        if (!res.ok) return;

        const data = await res.json();

        // data is an array of run objects from AgentOS
        // Each run has: run_input (user message), content (agent response), tools (tool calls)
        const loaded: ChatMessage[] = [];
        if (Array.isArray(data)) {
          for (const run of data) {
            // User message
            if (run.run_input) {
              const createdAt = run.created_at
                ? new Date(run.created_at).getTime() / 1000
                : Date.now() / 1000;
              loaded.push({
                role: "user",
                content: run.run_input,
                created_at: createdAt,
              });
            }

            // Agent response
            if (run.content) {
              const createdAt = run.created_at
                ? new Date(run.created_at).getTime() / 1000
                : Date.now() / 1000;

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
      agentId: string,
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
        const response = await fetch(
          `${API_BASE_URL}/agents/${agentId}/runs`,
          {
            method: "POST",
            body: formData,
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(`Agent returned ${response.status}`);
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

            // --- RunStarted ---
            if (chunk.event === RunEvent.RunStarted) {
              if (chunk.session_id) {
                newSessionId = chunk.session_id;
                setSessionId(chunk.session_id);
              }
            }

            // --- RunContent ---
            if (chunk.event === RunEvent.RunContent) {
              setMessages((prev) => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last?.role === "agent") {
                  if (typeof chunk.content === "string") {
                    const uniqueContent = chunk.content.replace(
                      lastContent,
                      ""
                    );
                    last.content += uniqueContent;
                    lastContent = chunk.content;
                  } else if (chunk.content !== null && chunk.content !== undefined) {
                    last.content += JSON.stringify(chunk.content);
                  }
                  last.tool_calls = processChunkToolCalls(
                    chunk,
                    last.tool_calls
                  );
                }
                return updated;
              });
            }

            // --- ToolCallStarted ---
            if (chunk.event === RunEvent.ToolCallStarted) {
              setMessages((prev) => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last?.role === "agent") {
                  last.tool_calls = processChunkToolCalls(
                    chunk,
                    last.tool_calls
                  );
                }
                return updated;
              });
            }

            // --- ToolCallCompleted ---
            if (chunk.event === RunEvent.ToolCallCompleted) {
              setMessages((prev) => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last?.role === "agent") {
                  // Mark tool as completed
                  if (chunk.tool) {
                    chunk.tool.completed = true;
                  }
                  if (chunk.tools) {
                    chunk.tools.forEach((tc) => {
                      tc.completed = true;
                    });
                  }
                  last.tool_calls = processChunkToolCalls(
                    chunk,
                    last.tool_calls
                  );
                }
                return updated;
              });
            }

            // --- RunCompleted ---
            if (chunk.event === RunEvent.RunCompleted) {
              setMessages((prev) => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last?.role === "agent") {
                  if (typeof chunk.content === "string") {
                    last.content = chunk.content;
                  } else if (chunk.content) {
                    last.content = JSON.stringify(chunk.content);
                  }
                  last.tool_calls = processChunkToolCalls(
                    chunk,
                    last.tool_calls
                  );
                  // Mark all tool calls as completed when run finishes
                  if (last.tool_calls) {
                    last.tool_calls = last.tool_calls.map((tc) => ({
                      ...tc,
                      completed: true,
                    }));
                  }
                  last.created_at =
                    chunk.created_at ?? last.created_at;
                }
                return updated;
              });
            }

            // --- RunError ---
            if (chunk.event === RunEvent.RunError) {
              const errorContent =
                (chunk.content as string) || "Error during run";
              setStreamingError(errorContent);
              setMessages((prev) => {
                const updated = [...prev];
                const last = updated[updated.length - 1];
                if (last?.role === "agent") {
                  last.streamingError = true;
                  last.content = errorContent;
                }
                return updated;
              });
            }
          }
        }
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          const errorMsg =
            err instanceof Error ? err.message : "Stream failed";
          setStreamingError(errorMsg);
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];
            if (last?.role === "agent") {
              last.streamingError = true;
              last.content = errorMsg;
            }
            return updated;
          });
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
