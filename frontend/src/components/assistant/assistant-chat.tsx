"use client";

import { useEffect, useRef } from "react";
import { MessageSquare } from "lucide-react";
import { AssistantMessage } from "./assistant-message";
import { AssistantInput } from "./assistant-input";
import type { ChatMessage } from "@/hooks/use-agent-stream";

interface AssistantChatProps {
  messages: ChatMessage[];
  isStreaming: boolean;
  reportId: number;
  onSend: (message: string) => void;
  onCancel: () => void;
}

export function AssistantChat({
  messages,
  isStreaming,
  reportId,
  onSend,
  onCancel,
}: AssistantChatProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  return (
    <div className="flex flex-col h-full">
      {/* Messages area */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center px-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-full bg-primary/10 mb-4">
              <MessageSquare className="h-8 w-8 text-primary" />
            </div>
            <h3 className="text-lg font-semibold mb-2">
              dbt Assistant
            </h3>
            <p className="text-muted-foreground text-sm max-w-md">
              Ask questions about your dbt run #{reportId}. I can query the
              database to help you analyze test failures, error patterns, and
              more.
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-6 max-w-lg">
              {[
                "Summarize the failures in this run",
                "Which models have the most errors?",
                "Show me the compiled SQL for failing tests",
                "What are the most common error types?",
              ].map((suggestion) => (
                <button
                  key={suggestion}
                  className="text-left text-sm rounded-lg border px-3 py-2 hover:bg-muted transition-colors"
                  onClick={() => onSend(suggestion)}
                  disabled={isStreaming}
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto py-4">
            {messages.map((msg, idx) => (
              <AssistantMessage key={idx} message={msg} />
            ))}
            {isStreaming && (
              <div className="flex items-center gap-2 px-4 py-2 text-muted-foreground text-sm">
                <div className="flex gap-1">
                  <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:0ms]" />
                  <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:150ms]" />
                  <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:300ms]" />
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Input area */}
      <AssistantInput
        onSend={onSend}
        onCancel={onCancel}
        isStreaming={isStreaming}
      />
    </div>
  );
}
