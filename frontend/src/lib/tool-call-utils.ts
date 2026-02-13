/**
 * Pure utility functions for processing tool calls and chat messages.
 *
 * No React dependency -- these operate on plain data structures.
 */

import type { ToolCall, ChatMessage, RunResponse } from "@/types/agent";

// ---------------------------------------------------------------------------
// Tool call deduplication
// ---------------------------------------------------------------------------

/**
 * Upsert a single tool call into an existing array (deduplicated by ID).
 */
export function processToolCall(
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

/**
 * Process all tool calls from a RunResponse chunk, attaching agent_name
 * from the chunk to each tool call.
 */
export function processChunkToolCalls(
  chunk: RunResponse,
  existing: ToolCall[] = []
): ToolCall[] {
  let updated = [...existing];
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
// Immutable message list helpers
// ---------------------------------------------------------------------------

/**
 * Apply an updater function to the last agent message in the array.
 * Returns the array unchanged if the last message is not an agent message.
 */
export function updateLastAgentMessage(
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

/**
 * Mark tool calls as completed (set completed: true) on a chunk before processing.
 */
export function markChunkToolsCompleted(chunk: RunResponse): RunResponse {
  const patched = { ...chunk };
  if (patched.tool) {
    patched.tool = { ...patched.tool, completed: true };
  }
  if (patched.tools) {
    patched.tools = patched.tools.map((tc) => ({ ...tc, completed: true }));
  }
  return patched;
}
