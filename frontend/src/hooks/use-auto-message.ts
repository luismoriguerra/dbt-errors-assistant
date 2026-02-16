"use client";

/**
 * Handles the "Ask assistant" flow: when the page loads with an `autoMessage`
 * query param, a new session is created and the message is sent automatically.
 *
 * Extracted from AssistantPage to reduce component complexity.
 */

import { useEffect, useRef } from "react";
import { createSessionReportMapping } from "@/lib/api";

interface UseAutoMessageOptions {
  reportId: number;
  teamId: string;
  searchParams: URLSearchParams;
  clearMessages: () => void;
  setSessionId: (id: string) => void;
  setSessionParam: (id: string | null) => Promise<URLSearchParams>;
  sendMessage: (teamId: string, msg: string, sessionId: string) => Promise<string | null | undefined>;
  onSessionCreated: () => void;
  /** Mutable ref -- set to false once first message is sent */
  isFirstMessageRef: React.MutableRefObject<boolean>;
}

/**
 * Returns `true` if an auto-message was detected (so the caller can skip
 * the normal session-load logic).
 */
export function useAutoMessage(opts: UseAutoMessageOptions): boolean {
  const {
    reportId,
    teamId,
    searchParams,
    clearMessages,
    setSessionId,
    setSessionParam,
    sendMessage,
    onSessionCreated,
    isFirstMessageRef,
  } = opts;

  const sentRef = useRef(false);
  const autoMessage = searchParams.get("autoMessage");

  useEffect(() => {
    if (!autoMessage || sentRef.current) return;
    sentRef.current = true;

    const decoded = decodeURIComponent(autoMessage);
    const newSessionId = crypto.randomUUID();

    clearMessages();
    setSessionId(newSessionId);
    setSessionParam(newSessionId);

    // Clean URL
    const url = new URL(window.location.href);
    url.searchParams.delete("autoMessage");
    url.searchParams.set("session", newSessionId);
    window.history.replaceState({}, "", url.toString());

    const messageToSend = `[Context: Analyzing dbt_run_id=${reportId}]\n\n${decoded}`;
    isFirstMessageRef.current = false;

    createSessionReportMapping(newSessionId, reportId).catch((err) =>
      console.warn("Failed to map session to report:", err)
    );

    sendMessage(teamId, messageToSend, newSessionId).then(() => {
      onSessionCreated();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Run only on mount

  return !!autoMessage;
}
