/**
 * Unified event matching for Agent and Team run events.
 *
 * Replaces six identical isXxx() functions with a single data-driven lookup.
 */

import { RunEvent, TeamRunEvent } from "@/types/agent";

const EVENT_PAIRS = {
  run_started: [RunEvent.RunStarted, TeamRunEvent.TeamRunStarted],
  run_content: [RunEvent.RunContent, TeamRunEvent.TeamRunContent],
  tool_call_started: [RunEvent.ToolCallStarted, TeamRunEvent.TeamToolCallStarted],
  tool_call_completed: [RunEvent.ToolCallCompleted, TeamRunEvent.TeamToolCallCompleted],
  run_completed: [RunEvent.RunCompleted, TeamRunEvent.TeamRunCompleted],
  run_error: [RunEvent.RunError, TeamRunEvent.TeamRunError],
} as const;

export type AgentEventType = keyof typeof EVENT_PAIRS;

/**
 * Check if a chunk event matches a logical event type (agent or team variant).
 *
 * @example isAgentEvent("run_started", chunk.event)
 */
export function isAgentEvent(type: AgentEventType, event: string): boolean {
  return (EVENT_PAIRS[type] as readonly string[]).includes(event);
}
