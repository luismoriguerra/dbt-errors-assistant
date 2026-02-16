"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { notFound, useSearchParams } from "next/navigation";
import { useQueryState } from "nuqs";
import { ArrowLeft } from "lucide-react";

import { Button } from "@/components/ui/button";
import { AssistantSidebar } from "@/components/assistant/assistant-sidebar";
import { AssistantChat } from "@/components/assistant/assistant-chat";
import { useAgentStream } from "@/hooks/use-agent-stream";
import { useAutoMessage } from "@/hooks/use-auto-message";
import { useBackgroundPolling } from "@/hooks/use-background-polling";
import { useBackgroundAnalysis } from "@/contexts/background-analysis-context";
import { createSessionReportMapping } from "@/lib/api";

const TEAM_ID = "dbt-team";

interface AssistantPageProps {
  params: Promise<{ id: string }>;
}

export default function AssistantPage({ params }: AssistantPageProps) {
  const { id } = use(params);
  const reportId = parseInt(id, 10);

  if (isNaN(reportId)) {
    notFound();
  }

  const searchParams = useSearchParams();
  const [sessionParam, setSessionParam] = useQueryState("session");
  const [refreshKey, setRefreshKey] = useState(0);
  const isFirstMessageRef = useRef(true);

  const {
    messages,
    isStreaming,
    sendMessage,
    loadSession,
    cancelStream,
    clearMessages,
    setSessionId,
  } = useAgentStream();

  const { analyses } = useBackgroundAnalysis();

  const bumpRefresh = useCallback(() => setRefreshKey((p) => p + 1), []);

  // Auto-send message from "Ask assistant" button (returns true if active)
  const hasAutoMessage = useAutoMessage({
    reportId,
    teamId: TEAM_ID,
    searchParams,
    clearMessages,
    setSessionId,
    setSessionParam,
    sendMessage,
    onSessionCreated: bumpRefresh,
    isFirstMessageRef,
  });

  // Load existing session on mount (skip if auto-message is active)
  useEffect(() => {
    if (sessionParam && !hasAutoMessage) {
      setSessionId(sessionParam);
      loadSession(sessionParam);
      isFirstMessageRef.current = false;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Run only on mount

  // Poll while a background analysis is running for this session
  useBackgroundPolling({
    sessionId: sessionParam,
    analyses,
    loadSession,
    onCompleted: bumpRefresh,
  });

  // Prepend context to the first message of a session
  const handleSend = useCallback(
    async (userMessage: string) => {
      const messageToSend = isFirstMessageRef.current
        ? `[Context: Analyzing dbt_run_id=${reportId}]\n\n${userMessage}`
        : userMessage;
      isFirstMessageRef.current = false;

      const effectiveSessionId = sessionParam ?? crypto.randomUUID();

      if (!sessionParam) {
        setSessionId(effectiveSessionId);
        setSessionParam(effectiveSessionId);
        createSessionReportMapping(effectiveSessionId, reportId).catch((err) =>
          console.warn("Failed to map session to report:", err)
        );
      }

      await sendMessage(TEAM_ID, messageToSend, effectiveSessionId);

      if (!sessionParam) {
        bumpRefresh();
      }
    },
    [reportId, sendMessage, sessionParam, setSessionParam, setSessionId, bumpRefresh]
  );

  const handleNewChat = useCallback(() => {
    isFirstMessageRef.current = true;
    clearMessages();
    setSessionParam(null);
  }, [clearMessages, setSessionParam]);

  const handleSelectSession = useCallback(
    async (selectedSessionId: string) => {
      setSessionParam(selectedSessionId);
      setSessionId(selectedSessionId);
      await loadSession(selectedSessionId);
    },
    [setSessionParam, setSessionId, loadSession]
  );

  return (
    <div className="flex flex-col h-screen">
      <header className="flex items-center gap-4 border-b px-4 py-3 shrink-0 bg-background">
        <Button variant="ghost" size="sm" asChild>
          <Link href={`/report/${id}`}>
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Report
          </Link>
        </Button>
        <h1 className="text-lg font-semibold">
          Run #{reportId} Assistant
        </h1>
      </header>

      <div className="flex flex-1 overflow-hidden">
        <AssistantSidebar
          teamId={TEAM_ID}
          reportId={reportId}
          currentSessionId={sessionParam}
          onNewChat={handleNewChat}
          onSelectSession={handleSelectSession}
          refreshKey={refreshKey}
        />

        <main className="flex-1 overflow-hidden">
          <AssistantChat
            messages={messages}
            isStreaming={isStreaming}
            reportId={reportId}
            onSend={handleSend}
            onCancel={cancelStream}
          />
        </main>
      </div>
    </div>
  );
}
