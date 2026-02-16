"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { MessageSquare, ArrowDown } from "lucide-react";
import { AssistantMessage } from "./assistant-message";
import { AssistantInput } from "./assistant-input";
import { DEFAULT_SUGGESTIONS } from "@/lib/constants";
import type { ChatMessage } from "@/hooks/use-agent-stream";

interface AssistantChatProps {
  messages: ChatMessage[];
  isStreaming: boolean;
  reportId: number;
  onSend: (message: string) => void;
  onCancel: () => void;
}

const SCROLL_THRESHOLD = 80; // px from bottom to consider "at bottom"

export function AssistantChat({
  messages,
  isStreaming,
  reportId,
  onSend,
  onCancel,
}: AssistantChatProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const userScrolledUpRef = useRef(false);
  const prevMessageCountRef = useRef(messages.length);
  const [showScrollButton, setShowScrollButton] = useState(false);

  // Check if scroll position is near the bottom
  const checkIfNearBottom = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return true;
    return el.scrollHeight - el.scrollTop - el.clientHeight < SCROLL_THRESHOLD;
  }, []);

  // Handle user scroll events
  const handleScroll = useCallback(() => {
    const nearBottom = checkIfNearBottom();
    if (!nearBottom) {
      userScrolledUpRef.current = true;
      setShowScrollButton(true);
    } else {
      userScrolledUpRef.current = false;
      setShowScrollButton(false);
    }
  }, [checkIfNearBottom]);

  // Auto-scroll to bottom only when user hasn't scrolled up
  useEffect(() => {
    // Always scroll for brand new user messages (message count increased)
    const isNewMessage = messages.length > prevMessageCountRef.current;
    const lastMessage = messages[messages.length - 1];
    const isNewUserMessage = isNewMessage && lastMessage?.role === "user";
    prevMessageCountRef.current = messages.length;

    if (isNewUserMessage) {
      // User just sent a message — always scroll to bottom and reset
      userScrolledUpRef.current = false;
      setShowScrollButton(false);
    }

    if (!userScrolledUpRef.current && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const scrollToBottom = useCallback(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
      userScrolledUpRef.current = false;
      setShowScrollButton(false);
    }
  }, []);

  return (
    <div className="flex flex-col h-full">
      {/* Messages area */}
      <div className="relative flex-1 overflow-hidden">
        <div
          ref={scrollRef}
          className="h-full overflow-y-auto"
          onScroll={handleScroll}
        >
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
                {DEFAULT_SUGGESTIONS.map((suggestion) => (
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

        {/* Scroll-to-bottom button — shown when user scrolled up during streaming */}
        {showScrollButton && isStreaming && messages.length > 0 && (
          <button
            onClick={scrollToBottom}
            className="absolute bottom-3 left-1/2 -translate-x-1/2 flex items-center gap-1.5 rounded-full bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground shadow-lg hover:bg-primary/90 transition-colors"
          >
            <ArrowDown className="h-3 w-3" />
            Follow stream
          </button>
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
