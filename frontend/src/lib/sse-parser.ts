/**
 * Pure SSE stream parser -- no React, no state.
 *
 * Reads a ReadableStream<Uint8Array> (from fetch response.body) and yields
 * parsed RunResponse objects one at a time.
 */

import type { RunResponse } from "@/types/agent";

/**
 * Async generator that consumes an SSE ReadableStream and yields parsed
 * RunResponse chunks. Handles buffering, line splitting, and JSON parsing.
 */
export async function* parseSSEStream(
  stream: ReadableStream<Uint8Array>
): AsyncGenerator<RunResponse> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;

        // Skip SSE event-type lines
        if (trimmed.startsWith("event:")) continue;

        // Extract JSON payload from "data:" prefix (or bare JSON)
        let jsonStr = trimmed;
        if (trimmed.startsWith("data:")) {
          jsonStr = trimmed.slice(5).trim();
        }

        if (!jsonStr) continue;

        try {
          yield JSON.parse(jsonStr) as RunResponse;
        } catch {
          // Malformed JSON -- skip
          continue;
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}
