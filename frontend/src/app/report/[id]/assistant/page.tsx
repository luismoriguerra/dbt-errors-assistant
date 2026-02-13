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
  const autoMessageSentRef = useRef(false);

  const {
    messages,
    isStreaming,
    sendMessage,
    loadSession,
    cancelStream,
    clearMessages,
    setSessionId,
  } = useAgentStream();

  // Load session on page load if session param is present in URL
  useEffect(() => {
    if (sessionParam) {
      setSessionId(sessionParam);
      loadSession(sessionParam);
      isFirstMessageRef.current = false; // Session already has messages
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Run only on mount

  // Auto-send message when arriving from "Ask assistant" button in error details
  useEffect(() => {
    const autoMessage = searchParams.get("autoMessage");
    if (autoMessage && !autoMessageSentRef.current) {
      autoMessageSentRef.current = true;
      const decoded = decodeURIComponent(autoMessage);

      // Remove autoMessage from URL without triggering navigation
      const url = new URL(window.location.href);
      url.searchParams.delete("autoMessage");
      window.history.replaceState({}, "", url.toString());

      // Send the message (handleSend is defined below, so we call it inline)
      // isFirstMessageRef is still true so the context prefix will be prepended
      const messageToSend = `[Context: Analyzing dbt_run_id=${reportId}]\n\n${decoded}`;
      isFirstMessageRef.current = false;

      sendMessage(TEAM_ID, messageToSend, sessionParam).then((newSessionId) => {
        if (newSessionId && newSessionId !== sessionParam) {
          setSessionParam(newSessionId);
          createSessionReportMapping(newSessionId, reportId).catch((err) =>
            console.warn("Failed to map session to report:", err)
          );
          setRefreshKey((prev) => prev + 1);
        }
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Run only on mount

  // Prepend context to the first message of a session
  const handleSend = useCallback(
    async (userMessage: string) => {
      const messageToSend = isFirstMessageRef.current
        ? `[Context: Analyzing dbt_run_id=${reportId}]\n\n${userMessage}`
        : userMessage;
      isFirstMessageRef.current = false;

      const newSessionId = await sendMessage(
        TEAM_ID,
        messageToSend,
        sessionParam
      );

      // Update URL with session id after first message
      if (newSessionId && newSessionId !== sessionParam) {
        setSessionParam(newSessionId);
        // Register session → report mapping so the sidebar filters correctly
        try {
          await createSessionReportMapping(newSessionId, reportId);
        } catch (err) {
          console.warn("Failed to map session to report:", err);
        }
        // Refresh sidebar to show new session
        setRefreshKey((prev) => prev + 1);
      }
    },
    [reportId, sendMessage, sessionParam, setSessionParam]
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
      {/* Top header bar */}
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

      {/* Main content: sidebar + chat */}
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
