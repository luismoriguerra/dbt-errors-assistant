"use client";

import { useState, useCallback, useRef } from "react";
import { API_BASE_URL } from "@/lib/constants";
import type { ToolCall, ChatMessage } from "@/types/agent";
import { parseSSEStream } from "@/lib/sse-parser";
import { isAgentEvent } from "@/lib/agent-events";
import {
  processChunkToolCalls,
  updateLastAgentMessage,
  markChunkToolsCompleted,
} from "@/lib/tool-call-utils";

// Re-export types for consumers
export type { ToolCall, ChatMessage, SessionEntry } from "@/types/agent";
export { RunEvent, TeamRunEvent } from "@/types/agent";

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
    async (agentSessionId: string) => {
      setSessionId(agentSessionId);
      setMessages([]);
      setStreamingError(null);

      try {
        const url = `${API_BASE_URL}/api/sessions/${agentSessionId}/runs`;
        const res = await fetch(url);
        if (!res.ok) return;

        const data = await res.json();
        const loaded: ChatMessage[] = [];

        if (Array.isArray(data)) {
          for (const run of data) {
            const userInput = run.input?.input_content || run.run_input;
            if (userInput) {
              const createdAt = run.created_at || Date.now() / 1000;
              loaded.push({ role: "user", content: userInput, created_at: createdAt });
            }

            if (run.content) {
              const createdAt = run.created_at || Date.now() / 1000;
              const toolCalls: ToolCall[] = (run.tools || []).map(
                (tool: Record<string, unknown>) => ({
                  role: "tool",
                  content: (tool.result as string) || null,
                  tool_call_id: (tool.tool_call_id as string) || "",
                  tool_name: (tool.tool_name as string) || "",
                  tool_args: (tool.tool_args as Record<string, unknown>) || {},
                  tool_call_error: (tool.tool_call_error as boolean) || false,
                  metrics: tool.metrics as { time: number } | undefined,
                  created_at: (tool.created_at as number) || createdAt,
                  completed: true,
                  agent_name: tool.agent_name as string | undefined,
                })
              );

              loaded.push({
                role: "agent",
                content: typeof run.content === "string" ? run.content : JSON.stringify(run.content),
                tool_calls: toolCalls.length > 0 ? toolCalls : undefined,
                created_at: createdAt,
              });
            }
          }
        }
        setMessages(loaded);
      } catch {
        // Silently fail -- session may not exist yet
      }
    },
    []
  );

  /** Send a message and stream the response */
  const sendMessage = useCallback(
    async (teamId: string, userMessage: string, existingSessionId?: string | null) => {
      setIsStreaming(true);
      setStreamingError(null);

      // Remove previous failed exchange if any
      setMessages((prev) => {
        if (prev.length >= 2) {
          const last = prev[prev.length - 1];
          const secondLast = prev[prev.length - 2];
          if (last.role === "agent" && last.streamingError && secondLast.role === "user") {
            return prev.slice(0, -2);
          }
        }
        return prev;
      });

      // Add user + empty agent placeholder
      const now = Date.now() / 1000;
      setMessages((prev) => [
        ...prev,
        { role: "user", content: userMessage, created_at: now },
        { role: "agent", content: "", created_at: now },
      ]);

      // Build FormData request
      const formData = new FormData();
      formData.append("message", userMessage);
      formData.append("stream", "true");
      formData.append("session_id", existingSessionId || sessionId || "");

      const controller = new AbortController();
      abortRef.current = controller;

      let lastContent = "";
      let newSessionId = existingSessionId || sessionId;

      try {
        const response = await fetch(`${API_BASE_URL}/teams/${teamId}/runs`, {
          method: "POST",
          body: formData,
          signal: controller.signal,
        });

        if (!response.ok) throw new Error(`Team returned ${response.status}`);
        if (!response.body) throw new Error("No response body");

        for await (const chunk of parseSSEStream(response.body)) {
          if (isAgentEvent("run_started", chunk.event)) {
            if (chunk.session_id) {
              newSessionId = chunk.session_id;
              setSessionId(chunk.session_id);
            }
          }

          if (isAgentEvent("run_content", chunk.event)) {
            setMessages((prev) =>
              updateLastAgentMessage(prev, (msg) => {
                let content = msg.content;
                if (typeof chunk.content === "string") {
                  content += chunk.content.slice(lastContent.length);
                  lastContent = chunk.content;
                } else if (chunk.content !== null && chunk.content !== undefined) {
                  content += JSON.stringify(chunk.content);
                }
                return { ...msg, content, tool_calls: processChunkToolCalls(chunk, msg.tool_calls) };
              })
            );
          }

          if (isAgentEvent("tool_call_started", chunk.event)) {
            setMessages((prev) =>
              updateLastAgentMessage(prev, (msg) => ({
                ...msg,
                tool_calls: processChunkToolCalls(chunk, msg.tool_calls),
              }))
            );
          }

          if (isAgentEvent("tool_call_completed", chunk.event)) {
            const completed = markChunkToolsCompleted(chunk);
            setMessages((prev) =>
              updateLastAgentMessage(prev, (msg) => ({
                ...msg,
                tool_calls: processChunkToolCalls(completed, msg.tool_calls),
              }))
            );
          }

          if (isAgentEvent("run_completed", chunk.event)) {
            setMessages((prev) =>
              updateLastAgentMessage(prev, (msg) => {
                let content = msg.content;
                if (typeof chunk.content === "string") content = chunk.content;
                else if (chunk.content) content = JSON.stringify(chunk.content);

                let toolCalls = processChunkToolCalls(chunk, msg.tool_calls);
                toolCalls = toolCalls.map((tc) => ({ ...tc, completed: true }));

                return { ...msg, content, tool_calls: toolCalls, created_at: chunk.created_at ?? msg.created_at };
              })
            );
          }

          if (isAgentEvent("run_error", chunk.event)) {
            const errorContent = typeof chunk.content === "string" ? chunk.content : "Error during run";
            setStreamingError(errorContent);
            setMessages((prev) =>
              updateLastAgentMessage(prev, (msg) => ({ ...msg, streamingError: true, content: errorContent }))
            );
          }
        }
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          const errorMsg = err instanceof Error ? err.message : "Stream failed";
          setStreamingError(errorMsg);
          setMessages((prev) =>
            updateLastAgentMessage(prev, (msg) => ({ ...msg, streamingError: true, content: errorMsg }))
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
