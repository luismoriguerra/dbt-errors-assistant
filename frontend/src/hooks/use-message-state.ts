"use client";

/**
 * Manages chat message state: add, update, clear, and load from a session.
 *
 * Extracted from useAgentStream to keep message state management separate
 * from streaming logic.
 */

import { useState, useCallback } from "react";
import { API_BASE_URL } from "@/lib/constants";
import type { ToolCall, ChatMessage } from "@/types/agent";
import { updateLastAgentMessage } from "@/lib/tool-call-utils";

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useMessageState() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streamingError, setStreamingError] = useState<string | null>(null);

  // ── Load messages from a previous session ──────────────────────────

  const loadSession = useCallback(async (agentSessionId: string) => {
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
  }, []);

  // ── Prepare messages before a new send ─────────────────────────────

  const prepareForSend = useCallback((userMessage: string) => {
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

    // Add user message + empty agent placeholder
    const now = Date.now() / 1000;
    setMessages((prev) => [
      ...prev,
      { role: "user", content: userMessage, created_at: now },
      { role: "agent", content: "", created_at: now },
    ]);
  }, []);

  // ── Immutable update helpers ───────────────────────────────────────

  const updateAgent = useCallback(
    (updater: (msg: ChatMessage) => ChatMessage) => {
      setMessages((prev) => updateLastAgentMessage(prev, updater));
    },
    []
  );

  const setError = useCallback((errorMsg: string) => {
    setStreamingError(errorMsg);
    setMessages((prev) =>
      updateLastAgentMessage(prev, (msg) => ({
        ...msg,
        streamingError: true,
        content: errorMsg,
      }))
    );
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
    setStreamingError(null);
  }, []);

  return {
    messages,
    streamingError,
    loadSession,
    prepareForSend,
    updateAgent,
    setError,
    clearMessages,
  };
}
