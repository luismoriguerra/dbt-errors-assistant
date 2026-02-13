"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus, MessageSquare, Trash2, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { getAgentSessions, deleteSession } from "@/lib/api";
import type { SessionEntry } from "@/lib/api";

const PAGE_SIZE = 10;

/** Compact relative-time formatter (e.g. "2h ago", "3d ago"). */
function timeAgo(value: string | number | undefined): string | null {
  if (value === undefined || value === null) return null;
  const ms =
    typeof value === "string" ? new Date(value).getTime() : value;
  if (Number.isNaN(ms) || ms <= 0) return null;

  const diffSec = Math.max(0, Math.floor((Date.now() - ms) / 1000));

  if (diffSec < 60) return "just now";
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `${months}mo ago`;
  return `${Math.floor(months / 12)}y ago`;
}

interface AssistantSidebarProps {
  teamId: string;
  reportId: number;
  currentSessionId: string | null;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  /** Incremented when we need to refetch sessions (e.g. after first message) */
  refreshKey: number;
}

export function AssistantSidebar({
  teamId,
  reportId,
  currentSessionId,
  onNewChat,
  onSelectSession,
  refreshKey,
}: AssistantSidebarProps) {
  const [sessions, setSessions] = useState<SessionEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingMore, setIsLoadingMore] = useState(false);

  // Fetch the first page whenever dependencies change
  useEffect(() => {
    let cancelled = false;

    async function load() {
      setIsLoading(true);
      try {
        const data = await getAgentSessions(teamId, reportId, PAGE_SIZE, 0);
        if (!cancelled) {
          setSessions(data.sessions);
          setTotal(data.total);
        }
      } catch (err) {
        console.warn("Failed to load sessions:", err);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [teamId, reportId, refreshKey]);

  // Load more handler
  const handleLoadMore = useCallback(async () => {
    setIsLoadingMore(true);
    try {
      const data = await getAgentSessions(
        teamId,
        reportId,
        PAGE_SIZE,
        sessions.length
      );
      setSessions((prev) => [...prev, ...data.sessions]);
      setTotal(data.total);
    } catch (err) {
      console.warn("Failed to load more sessions:", err);
    } finally {
      setIsLoadingMore(false);
    }
  }, [teamId, reportId, sessions.length]);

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
      setTotal((prev) => Math.max(0, prev - 1));
      if (currentSessionId === sessionId) {
        onNewChat();
      }
    } catch (err) {
      toast.error("Failed to delete session");
      console.error("Delete session error:", err);
    }
  };

  const hasMore = sessions.length < total;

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
          <>
            {sessions.map((session) => {
              const ago = timeAgo(
                session.last_message_at ?? session.updated_at
              );
              return (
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
                    {session.session_name ||
                      `Session ${session.session_id.slice(0, 8)}`}
                  </span>
                  {ago && (
                    <span className="shrink-0 text-[10px] text-muted-foreground whitespace-nowrap">
                      {ago}
                    </span>
                  )}
                  <button
                    aria-label={`Delete session ${session.session_name || session.session_id.slice(0, 8)}`}
                    className="opacity-0 group-hover:opacity-100 shrink-0 text-muted-foreground hover:text-destructive transition-opacity"
                    onClick={(e) => handleDelete(e, session.session_id)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })}

            {/* View More */}
            {hasMore && (
              <Button
                variant="ghost"
                size="sm"
                className="w-full text-xs text-muted-foreground mt-1"
                disabled={isLoadingMore}
                onClick={handleLoadMore}
              >
                {isLoadingMore ? (
                  <Loader2 className="h-3 w-3 animate-spin mr-1" />
                ) : null}
                {isLoadingMore ? "Loading..." : "View more"}
              </Button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
