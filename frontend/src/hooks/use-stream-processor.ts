"use client";

/**
 * Processes a team SSE stream: accumulates content per agent, throttles
 * React state flushes, and delegates tool-call / completion events.
 *
 * Extracted from useAgentStream to isolate the event-handling complexity
 * from message-state management and session lifecycle.
 */

import type { ToolCall, ChatMessage, RunResponse } from "@/types/agent";
import {
  isAgentEvent,
  isTeamRunContent,
  isTeamRunCompleted,
  isMemberRunCompleted,
  isMemberRunContent,
} from "@/lib/agent-events";
import {
  processChunkToolCalls,
  markChunkToolsCompleted,
} from "@/lib/tool-call-utils";

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const CONTENT_FLUSH_MS = 50;

// ---------------------------------------------------------------------------
// Processor
// ---------------------------------------------------------------------------

export interface StreamProcessorCallbacks {
  /** Called to replace the last agent message with new content/tools. */
  updateAgent: (updater: (msg: ChatMessage) => ChatMessage) => void;
  /** Called when a session ID is received from the stream. */
  onSessionId: (sessionId: string) => void;
  /** Called when a streaming error event arrives. */
  onError: (message: string) => void;
}

/**
 * Process all chunks from a team SSE stream. This is the core loop that was
 * previously inlined inside `sendMessage`.
 *
 * Content from team-leader events is accumulated and flushed to React state
 * at most once per `CONTENT_FLUSH_MS`.  Member content events are ignored
 * (their tool calls are still tracked).
 */
export async function processTeamStream(
  chunks: AsyncIterable<RunResponse>,
  callbacks: StreamProcessorCallbacks
): Promise<void> {
  const { updateAgent, onSessionId, onError } = callbacks;

  // Per-agent cumulative content tracking
  const lastContentByAgent = new Map<string, string>();
  let localContent = "";
  let localToolCalls: ToolCall[] = [];
  let lastFlushAt = 0;
  let hasPending = false;

  const flush = () => {
    const c = localContent;
    const tc = localToolCalls;
    updateAgent((msg) => ({ ...msg, content: c, tool_calls: tc }));
    hasPending = false;
  };

  const throttledFlush = () => {
    const now = performance.now();
    if (now - lastFlushAt >= CONTENT_FLUSH_MS) {
      lastFlushAt = now;
      flush();
    } else {
      hasPending = true;
    }
  };

  for await (const chunk of chunks) {
    // ── Session ID ────────────────────────────────────────────────
    if (isAgentEvent("run_started", chunk.event) && chunk.session_id) {
      onSessionId(chunk.session_id);
    }

    // ── Team-leader content (shown to user) ───────────────────────
    if (isTeamRunContent(chunk.event)) {
      if (typeof chunk.content === "string") {
        const agentKey = chunk.agent_name || "__default__";
        const prev = lastContentByAgent.get(agentKey) || "";

        if (chunk.content.length > prev.length && chunk.content.startsWith(prev)) {
          localContent += chunk.content.slice(prev.length);
        } else if (chunk.content !== prev) {
          localContent += chunk.content;
        }

        lastContentByAgent.set(agentKey, chunk.content);
      } else if (chunk.content !== null && chunk.content !== undefined) {
        localContent += JSON.stringify(chunk.content);
      }
      localToolCalls = processChunkToolCalls(chunk, localToolCalls);
      throttledFlush();
    }

    // ── Member content (only track tool calls) ────────────────────
    if (isMemberRunContent(chunk.event)) {
      localToolCalls = processChunkToolCalls(chunk, localToolCalls);
    }

    // ── Tool call started (skip delegation internals) ─────────────
    if (
      isAgentEvent("tool_call_started", chunk.event) &&
      chunk.tool?.tool_name !== "delegate_task_to_member"
    ) {
      if (hasPending) flush();
      localToolCalls = processChunkToolCalls(chunk, localToolCalls);
      updateAgent((msg) => ({
        ...msg,
        content: localContent,
        tool_calls: localToolCalls,
      }));
    }

    // ── Tool call completed ───────────────────────────────────────
    if (isAgentEvent("tool_call_completed", chunk.event)) {
      const completed = markChunkToolsCompleted(chunk);
      localToolCalls = processChunkToolCalls(completed, localToolCalls);
      updateAgent((msg) => ({
        ...msg,
        content: localContent,
        tool_calls: localToolCalls,
      }));
    }

    // ── Team run completed ────────────────────────────────────────
    if (isTeamRunCompleted(chunk.event)) {
      let finalContent = localContent;
      if (typeof chunk.content === "string") finalContent = chunk.content;
      else if (chunk.content) finalContent = JSON.stringify(chunk.content);

      let toolCalls = processChunkToolCalls(chunk, localToolCalls);
      toolCalls = toolCalls
        .map((tc) => ({ ...tc, completed: true }))
        .filter((tc) => tc.tool_name !== "delegate_task_to_member");

      updateAgent((msg) => ({
        ...msg,
        content: finalContent,
        tool_calls: toolCalls,
        created_at: chunk.created_at ?? msg.created_at,
      }));

      localContent = "";
      localToolCalls = [];
      lastContentByAgent.clear();
      hasPending = false;
    }

    // ── Member run completed ──────────────────────────────────────
    if (isMemberRunCompleted(chunk.event)) {
      const completed = markChunkToolsCompleted(chunk);
      localToolCalls = processChunkToolCalls(completed, localToolCalls);
      localToolCalls = localToolCalls.map((tc) => ({ ...tc, completed: true }));
      updateAgent((msg) => ({
        ...msg,
        content: localContent,
        tool_calls: localToolCalls,
      }));
    }

    // ── Error ─────────────────────────────────────────────────────
    if (isAgentEvent("run_error", chunk.event)) {
      const errorContent =
        typeof chunk.content === "string" ? chunk.content : "Error during run";
      onError(errorContent);
    }
  }

  // Final flush for anything that didn't make the last throttle window
  if (hasPending) flush();
}
