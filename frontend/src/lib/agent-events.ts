/**
 * Unified event matching for Agent and Team run events.
 *
 * Provides both combined matchers (agent OR team variant) and granular
 * matchers for team-only / member-only events used to correctly handle
 * supervisor team streams where member agent events should be treated
 * differently from team-leader events.
 */

import { RunEvent, TeamRunEvent } from "@/types/agent";

// Combined matchers -- match either Agent or Team variant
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

// ---------------------------------------------------------------------------
// Granular matchers for team vs member events
// ---------------------------------------------------------------------------

/** Only matches team-leader content events (not member RunContent). */
export function isTeamRunContent(event: string): boolean {
  return event === TeamRunEvent.TeamRunContent;
}

/** Only matches team-leader run completion (not member RunCompleted). */
export function isTeamRunCompleted(event: string): boolean {
  return event === TeamRunEvent.TeamRunCompleted;
}

/** Only matches member agent run completion (not team-level). */
export function isMemberRunCompleted(event: string): boolean {
  return event === RunEvent.RunCompleted;
}

/** Only matches member agent content events (not team-level). */
export function isMemberRunContent(event: string): boolean {
  return event === RunEvent.RunContent;
}
