"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { User, Bot, AlertTriangle } from "lucide-react";
import { cn } from "@/lib/utils";
import { AssistantToolCall } from "./assistant-tool-call";
import type { ChatMessage } from "@/hooks/use-agent-stream";

interface AssistantMessageProps {
  message: ChatMessage;
}

export function AssistantMessage({ message }: AssistantMessageProps) {
  const isUser = message.role === "user";

  return (
    <div
      className={cn(
        "flex gap-3 px-4 py-4 w-full",
        isUser ? "justify-end" : "justify-start"
      )}
    >
      {/* Avatar */}
      {!isUser && (
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
          <Bot className="h-4 w-4" />
        </div>
      )}

      {/* Content */}
      <div
        className={cn(
          "rounded-lg px-4 py-3",
          isUser
            ? "bg-primary text-primary-foreground max-w-[80%]"
            : "bg-muted flex-1 max-w-full",
          message.streamingError && "border border-destructive bg-destructive/10"
        )}
      >
        {message.streamingError && (
          <div className="flex items-center gap-2 text-destructive text-sm mb-2">
            <AlertTriangle className="h-4 w-4" />
            <span>Error</span>
          </div>
        )}

        {/* Tool calls */}
        {message.tool_calls && message.tool_calls.length > 0 && (
          <div className="mb-3">
            {message.tool_calls.map((tc, idx) => (
              <AssistantToolCall key={tc.tool_call_id || idx} toolCall={tc} />
            ))}
          </div>
        )}

        {/* Message content */}
        {message.content && (
          <div
            className={cn(
              "prose prose-sm max-w-none",
              isUser
                ? "prose-invert"
                : "prose-neutral dark:prose-invert",
              // Better prose styling
              "[&_table]:w-full [&_table]:border-collapse",
              "[&_th]:border [&_th]:border-border [&_th]:bg-muted [&_th]:px-3 [&_th]:py-2 [&_th]:text-left [&_th]:font-semibold",
              "[&_td]:border [&_td]:border-border [&_td]:px-3 [&_td]:py-2",
              "[&_tr:nth-child(even)]:bg-muted/30",
              "[&_ul]:list-disc [&_ul]:pl-6",
              "[&_ol]:list-decimal [&_ol]:pl-6",
              "[&_li]:my-1",
              "[&_blockquote]:border-l-4 [&_blockquote]:border-border [&_blockquote]:pl-4 [&_blockquote]:italic"
            )}
          >
            {isUser ? (
              <p className="whitespace-pre-wrap m-0">{message.content}</p>
            ) : (
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  // Style tables nicely
                  table: ({ children }) => (
                    <div className="overflow-x-auto my-4 rounded-lg border border-border">
                      <table className="w-full text-sm">{children}</table>
                    </div>
                  ),
                  thead: ({ children }) => (
                    <thead className="bg-muted">{children}</thead>
                  ),
                  // Style code blocks
                  pre: ({ children }) => (
                    <pre className="bg-zinc-900 dark:bg-zinc-950 text-zinc-100 rounded-lg p-4 overflow-x-auto text-sm my-3 border border-border">
                      {children}
                    </pre>
                  ),
                  code: ({ children, className }) => {
                    const isBlock = className?.includes("language-");
                    if (isBlock) return <code className={cn(className, "text-sm")}>{children}</code>;
                    return (
                      <code className="bg-muted rounded px-1.5 py-0.5 text-sm font-mono text-foreground">
                        {children}
                      </code>
                    );
                  },
                  // Better heading styles
                  h1: ({ children }) => (
                    <h1 className="text-xl font-bold mt-6 mb-3 first:mt-0">{children}</h1>
                  ),
                  h2: ({ children }) => (
                    <h2 className="text-lg font-semibold mt-5 mb-2 first:mt-0">{children}</h2>
                  ),
                  h3: ({ children }) => (
                    <h3 className="text-base font-semibold mt-4 mb-2 first:mt-0">{children}</h3>
                  ),
                  // Better paragraph spacing
                  p: ({ children }) => (
                    <p className="my-2 first:mt-0 last:mb-0 leading-relaxed">{children}</p>
                  ),
                  // Better link styling
                  a: ({ children, href }) => (
                    <a
                      href={href}
                      className="text-primary underline underline-offset-2 hover:text-primary/80"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {children}
                    </a>
                  ),
                  // Strong/bold
                  strong: ({ children }) => (
                    <strong className="font-semibold">{children}</strong>
                  ),
                  // Horizontal rule
                  hr: () => <hr className="my-4 border-border" />,
                }}
              >
                {message.content}
              </ReactMarkdown>
            )}
          </div>
        )}
      </div>

      {/* User avatar */}
      {isUser && (
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-secondary text-secondary-foreground">
          <User className="h-4 w-4" />
        </div>
      )}
    </div>
  );
}
