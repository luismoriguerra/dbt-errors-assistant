"use client";

import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { streamTeamRun } from "@/lib/stream-client";
import { isAgentEvent } from "@/lib/agent-events";
import { createSessionReportMapping } from "@/lib/api";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface Analysis {
  key: string;
  sessionId: string;
  status: "running" | "completed" | "error";
  reportId: number;
  startedAt: number;
}

interface BackgroundAnalysisContextValue {
  analyses: Map<string, Analysis>;
  startAnalysis: (
    key: string,
    reportId: number,
    message: string
  ) => string;
  getAnalysis: (key: string) => Analysis | undefined;
}

const TEAM_ID = "dbt-team";

// ---------------------------------------------------------------------------
// Context
// ---------------------------------------------------------------------------

const BackgroundAnalysisContext =
  createContext<BackgroundAnalysisContextValue | null>(null);

export function useBackgroundAnalysis() {
  const ctx = useContext(BackgroundAnalysisContext);
  if (!ctx) {
    throw new Error(
      "useBackgroundAnalysis must be used inside BackgroundAnalysisProvider"
    );
  }
  return ctx;
}

// ---------------------------------------------------------------------------
// Provider
// ---------------------------------------------------------------------------

export function BackgroundAnalysisProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [analyses, setAnalyses] = useState<Map<string, Analysis>>(
    () => new Map()
  );
  // Keep abort controllers so we could cancel if needed in the future
  const abortRefs = useRef<Map<string, AbortController>>(new Map());

  const updateAnalysis = useCallback(
    (key: string, patch: Partial<Analysis>) => {
      setAnalyses((prev) => {
        const next = new Map(prev);
        const existing = next.get(key);
        if (existing) {
          next.set(key, { ...existing, ...patch });
        }
        return next;
      });
    },
    []
  );

  const startAnalysis = useCallback(
    (key: string, reportId: number, message: string): string => {
      const sessionId = crypto.randomUUID();

      const analysis: Analysis = {
        key,
        sessionId,
        status: "running",
        reportId,
        startedAt: Date.now(),
      };

      setAnalyses((prev) => {
        const next = new Map(prev);
        next.set(key, analysis);
        return next;
      });

      // Map session to report immediately
      createSessionReportMapping(sessionId, reportId).catch((err) =>
        console.warn("Failed to map session to report:", err)
      );

      // Fire-and-forget background stream
      const controller = new AbortController();
      abortRefs.current.set(key, controller);

      const messageToSend = `[Context: Analyzing dbt_run_id=${reportId}]\n\n${message}`;

      (async () => {
        try {
          const chunks = streamTeamRun({
            teamId: TEAM_ID,
            message: messageToSend,
            sessionId,
            signal: controller.signal,
          });

          for await (const chunk of chunks) {
            if (isAgentEvent("run_completed", chunk.event)) {
              updateAnalysis(key, { status: "completed" });
            }
            if (isAgentEvent("run_error", chunk.event)) {
              updateAnalysis(key, { status: "error" });
            }
          }

          // If stream ends without explicit run_completed, mark completed
          setAnalyses((prev) => {
            const existing = prev.get(key);
            if (existing && existing.status === "running") {
              const next = new Map(prev);
              next.set(key, { ...existing, status: "completed" });
              return next;
            }
            return prev;
          });
        } catch (err) {
          if ((err as Error).name !== "AbortError") {
            updateAnalysis(key, { status: "error" });
          }
        } finally {
          abortRefs.current.delete(key);
        }
      })();

      return sessionId;
    },
    [updateAnalysis]
  );

  const getAnalysis = useCallback(
    (key: string): Analysis | undefined => {
      return analyses.get(key);
    },
    [analyses]
  );

  return (
    <BackgroundAnalysisContext.Provider
      value={{ analyses, startAnalysis, getAnalysis }}
    >
      {children}
    </BackgroundAnalysisContext.Provider>
  );
}
