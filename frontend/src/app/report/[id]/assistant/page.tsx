"use client";

import { use, useCallback, useState } from "react";
import Link from "next/link";
import { useQueryState } from "nuqs";
import { ArrowLeft } from "lucide-react";

import { Button } from "@/components/ui/button";
import { AssistantSidebar } from "@/components/assistant/assistant-sidebar";
import { AssistantChat } from "@/components/assistant/assistant-chat";
import { useAgentStream } from "@/hooks/use-agent-stream";

const AGENT_ID = "dbt-assistant";

interface AssistantPageProps {
  params: Promise<{ id: string }>;
}

export default function AssistantPage({ params }: AssistantPageProps) {
  const { id } = use(params);
  const reportId = parseInt(id, 10);

  const [sessionParam, setSessionParam] = useQueryState("session");
  const [refreshKey, setRefreshKey] = useState(0);

  const {
    messages,
    isStreaming,
    sessionId,
    sendMessage,
    loadSession,
    cancelStream,
    clearMessages,
    setSessionId,
  } = useAgentStream();

  // Prepend context to the first message of a session
  const handleSend = useCallback(
    async (userMessage: string) => {
      const isFirstMessage = messages.length === 0;
      const messageToSend = isFirstMessage
        ? `[Context: Analyzing dbt_run_id=${reportId}]\n\n${userMessage}`
        : userMessage;

      const newSessionId = await sendMessage(
        AGENT_ID,
        messageToSend,
        sessionParam
      );

      // Update URL with session id after first message
      if (newSessionId && newSessionId !== sessionParam) {
        setSessionParam(newSessionId);
        // Refresh sidebar to show new session
        setRefreshKey((prev) => prev + 1);
      }
    },
    [messages.length, reportId, sendMessage, sessionParam, setSessionParam]
  );

  const handleNewChat = useCallback(() => {
    clearMessages();
    setSessionParam(null);
  }, [clearMessages, setSessionParam]);

  const handleSelectSession = useCallback(
    async (selectedSessionId: string) => {
      setSessionParam(selectedSessionId);
      setSessionId(selectedSessionId);
      await loadSession(selectedSessionId, AGENT_ID);
    },
    [setSessionParam, setSessionId, loadSession]
  );

  return (
    <div className="flex flex-col h-screen">
      {/* Top header bar */}
      <header className="flex items-center gap-4 border-b px-4 py-3 shrink-0 bg-background">
        <Link href={`/report/${id}`}>
          <Button variant="ghost" size="sm">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Report
          </Button>
        </Link>
        <h1 className="text-lg font-semibold">
          Run #{reportId} Assistant
        </h1>
      </header>

      {/* Main content: sidebar + chat */}
      <div className="flex flex-1 overflow-hidden">
        <AssistantSidebar
          agentId={AGENT_ID}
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
