/**
 * Shared stream client for sending messages to team/agent runs.
 *
 * Centralises the fetch + SSE parsing logic so that both `useAgentStream`
 * and `BackgroundAnalysisProvider` consume the same code path.
 */

import { API_BASE_URL } from "@/lib/constants";
import { parseSSEStream } from "@/lib/sse-parser";
import type { RunResponse } from "@/types/agent";

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

export interface StreamTeamRunOptions {
  teamId: string;
  message: string;
  sessionId: string;
  signal?: AbortSignal;
}

/**
 * Send a message to a team run endpoint and yield parsed SSE chunks.
 *
 * Callers iterate the async generator and handle events as they see fit.
 * Throws on non-OK responses or missing body.
 */
export async function* streamTeamRun(
  opts: StreamTeamRunOptions
): AsyncGenerator<RunResponse> {
  const formData = new FormData();
  formData.append("message", opts.message);
  formData.append("stream", "true");
  formData.append("session_id", opts.sessionId);

  const response = await fetch(
    `${API_BASE_URL}/teams/${opts.teamId}/runs`,
    {
      method: "POST",
      body: formData,
      signal: opts.signal,
    }
  );

  if (!response.ok) throw new Error(`Team returned ${response.status}`);
  if (!response.body) throw new Error("No response body");

  yield* parseSSEStream(response.body);
}
