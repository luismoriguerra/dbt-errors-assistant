"use client";

/**
 * Polls session data while a background analysis is running for the
 * current session. Stops when the analysis completes or errors.
 *
 * Extracted from AssistantPage to keep polling logic separate from UI.
 */

import { useEffect, useRef } from "react";
import type { Analysis } from "@/contexts/background-analysis-context";

interface UseBackgroundPollingOptions {
  sessionId: string | null;
  analyses: Map<string, Analysis>;
  loadSession: (id: string) => Promise<void>;
  onCompleted: () => void;
}

export function useBackgroundPolling(opts: UseBackgroundPollingOptions) {
  const { sessionId, analyses, loadSession, onCompleted } = opts;
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!sessionId) return;

    // Find matching background analysis for this session
    let analysis: Analysis | undefined;
    for (const a of analyses.values()) {
      if (a.sessionId === sessionId) {
        analysis = a;
        break;
      }
    }

    if (!analysis) return;

    if (analysis.status === "running") {
      if (!pollRef.current) {
        pollRef.current = setInterval(() => {
          loadSession(sessionId);
        }, 3000);
      }
    } else {
      // Finished -- final reload and stop polling
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
        loadSession(sessionId);
        onCompleted();
      }
    }

    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, [sessionId, analyses, loadSession, onCompleted]);
}
