"use client";

import { useEffect, useState } from "react";
import { Plus, MessageSquare, Trash2, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { getAgentSessions, deleteSession } from "@/lib/api";
import type { SessionEntry } from "@/lib/api";

interface AssistantSidebarProps {
  agentId: string;
  reportId: number;
  currentSessionId: string | null;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  /** Incremented when we need to refetch sessions (e.g. after first message) */
  refreshKey: number;
}

export function AssistantSidebar({
  agentId,
  reportId,
  currentSessionId,
  onNewChat,
  onSelectSession,
  refreshKey,
}: AssistantSidebarProps) {
  const [sessions, setSessions] = useState<SessionEntry[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setIsLoading(true);
      try {
        const data = await getAgentSessions(agentId, reportId);
        if (!cancelled) {
          // Sort by created_at descending (most recent first)
          // created_at can be an ISO string or epoch number
          const toTs = (v: string | number | undefined): number =>
            typeof v === "string" ? new Date(v).getTime() : (v ?? 0);
          const sorted = [...data].sort(
            (a, b) => toTs(b.created_at) - toTs(a.created_at)
          );
          setSessions(sorted);
        }
      } catch (err) {
        // Only show error if it's not a "no sessions" error
        console.warn("Failed to load sessions:", err);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [agentId, reportId, refreshKey]);

  const handleDelete = async (
    e: React.MouseEvent,
    sessionId: string
  ) => {
    e.stopPropagation();
    try {
      await deleteSession(sessionId);
      setSessions((prev) =>
        prev.filter((s) => s.session_id !== sessionId)
      );
      if (currentSessionId === sessionId) {
        onNewChat();
      }
    } catch (err) {
      toast.error("Failed to delete session");
      console.error("Delete session error:", err);
    }
  };

  return (
    <div className="flex flex-col h-full w-64 border-r bg-muted/30">
      {/* Header */}
      <div className="p-3 border-b">
        <Button
          onClick={onNewChat}
          variant="outline"
          className="w-full justify-start gap-2"
        >
          <Plus className="h-4 w-4" />
          New Chat
        </Button>
      </div>

      {/* Session list */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
          </div>
        ) : sessions.length === 0 ? (
          <p className="text-xs text-muted-foreground text-center py-8 px-2">
            No previous sessions. Start a new chat to begin.
          </p>
        ) : (
          sessions.map((session) => (
            <div
              key={session.session_id}
              role="button"
              tabIndex={0}
              className={cn(
                "group flex items-center gap-2 w-full rounded-md px-3 py-2 text-sm text-left transition-colors hover:bg-muted cursor-pointer",
                currentSessionId === session.session_id && "bg-muted"
              )}
              onClick={() => onSelectSession(session.session_id)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onSelectSession(session.session_id);
                }
              }}
            >
              <MessageSquare className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
              <span className="flex-1 truncate">
                {session.session_name || `Session ${session.session_id.slice(0, 8)}`}
              </span>
              <button
                aria-label={`Delete session ${session.session_name || session.session_id.slice(0, 8)}`}
                className="opacity-0 group-hover:opacity-100 shrink-0 text-muted-foreground hover:text-destructive transition-opacity"
                onClick={(e) => handleDelete(e, session.session_id)}
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
