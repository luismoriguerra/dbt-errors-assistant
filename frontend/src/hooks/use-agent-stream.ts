"use client";

/**
 * Orchestrator hook that composes useMessageState and the stream processor
 * to provide a simple send/receive interface for the assistant UI.
 */

import { useState, useCallback, useRef } from "react";
import { useMessageState } from "@/hooks/use-message-state";
import { streamTeamRun } from "@/lib/stream-client";
import { processTeamStream } from "@/hooks/use-stream-processor";

// Re-export types for consumers
export type { ToolCall, ChatMessage, SessionEntry } from "@/types/agent";
export { RunEvent, TeamRunEvent } from "@/types/agent";

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useAgentStream() {
  const {
    messages,
    streamingError,
    loadSession: loadSessionMessages,
    prepareForSend,
    updateAgent,
    setError,
    clearMessages: clearState,
  } = useMessageState();

  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  /** Load messages from a previous session */
  const loadSession = useCallback(
    async (agentSessionId: string) => {
      setSessionId(agentSessionId);
      await loadSessionMessages(agentSessionId);
    },
    [loadSessionMessages]
  );

  /** Send a message and stream the response */
  const sendMessage = useCallback(
    async (teamId: string, userMessage: string, existingSessionId?: string | null) => {
      setIsStreaming(true);
      prepareForSend(userMessage);

      const controller = new AbortController();
      abortRef.current = controller;

      let newSessionId = existingSessionId || sessionId;

      try {
        const chunks = streamTeamRun({
          teamId,
          message: userMessage,
          sessionId: existingSessionId || sessionId || "",
          signal: controller.signal,
        });

        await processTeamStream(chunks, {
          updateAgent,
          onSessionId: (id) => {
            newSessionId = id;
            setSessionId(id);
          },
          onError: setError,
        });
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          const errorMsg = err instanceof Error ? err.message : "Stream failed";
          setError(errorMsg);
        }
      } finally {
        setIsStreaming(false);
        abortRef.current = null;
      }

      return newSessionId;
    },
    [sessionId, prepareForSend, updateAgent, setError]
  );

  /** Cancel an in-flight stream */
  const cancelStream = useCallback(() => {
    abortRef.current?.abort();
    setIsStreaming(false);
  }, []);

  /** Clear messages and start fresh */
  const clearMessages = useCallback(() => {
    clearState();
    setSessionId(null);
  }, [clearState]);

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
