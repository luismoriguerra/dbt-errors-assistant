"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Database, Loader2, CheckCircle2, XCircle } from "lucide-react";
import type { ToolCall } from "@/hooks/use-agent-stream";
import { cn } from "@/lib/utils";

interface AssistantToolCallProps {
  toolCall: ToolCall;
}

export function AssistantToolCall({ toolCall }: AssistantToolCallProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const isCompleted = toolCall.completed === true;
  const isError = toolCall.tool_call_error;

  return (
    <div className="my-2 rounded-lg border bg-muted/50 text-sm">
      <button
        className="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-muted/80 transition-colors"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        {isExpanded ? (
          <ChevronDown className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        )}
        <Database className="h-3.5 w-3.5 shrink-0 text-blue-500" />
        <span className="font-medium truncate">{toolCall.tool_name}</span>
        <span className="ml-auto shrink-0">
          {isError ? (
            <XCircle className="h-3.5 w-3.5 text-destructive" />
          ) : isCompleted ? (
            <CheckCircle2 className="h-3.5 w-3.5 text-green-500" />
          ) : (
            <Loader2 className="h-3.5 w-3.5 animate-spin text-muted-foreground" />
          )}
        </span>
      </button>

      {isExpanded && (
        <div className="border-t px-3 py-2 space-y-2">
          {toolCall.tool_args && Object.keys(toolCall.tool_args).length > 0 && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-1">
                Arguments
              </p>
              <pre className="text-xs bg-background rounded p-2 overflow-x-auto whitespace-pre-wrap break-all">
                {JSON.stringify(toolCall.tool_args, null, 2)}
              </pre>
            </div>
          )}

          {toolCall.content && (
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-1">
                Result
              </p>
              <pre
                className={cn(
                  "text-xs rounded p-2 overflow-x-auto whitespace-pre-wrap break-all max-h-64 overflow-y-auto",
                  isError ? "bg-destructive/10 text-destructive" : "bg-background"
                )}
              >
                {toolCall.content}
              </pre>
            </div>
          )}

          {toolCall.metrics?.time != null && (
            <p className="text-xs text-muted-foreground">
              Took {toolCall.metrics.time.toFixed(2)}s
            </p>
          )}
        </div>
      )}
    </div>
  );
}
