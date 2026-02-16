"use client";

import { useRouter } from "next/navigation";
import { Play, Loader2, CheckCircle, ExternalLink, type LucideIcon } from "lucide-react";
import { useBackgroundAnalysis } from "@/contexts/background-analysis-context";

// ---------------------------------------------------------------------------
// Status config -- single source of truth for button appearance
// ---------------------------------------------------------------------------

interface StatusConfig {
  Icon: LucideIcon;
  label: string;
  color: string;
  animate?: boolean;
  showLink?: boolean;
}

const STATUS_CONFIG: Record<string, StatusConfig> = {
  idle:      { Icon: Play,       label: "Run analysis",   color: "bg-green-600 hover:bg-green-700" },
  running:   { Icon: Loader2,    label: "View analysis",  color: "bg-amber-600 hover:bg-amber-700", animate: true, showLink: true },
  completed: { Icon: CheckCircle, label: "View analysis", color: "bg-green-600 hover:bg-green-700", showLink: true },
  error:     { Icon: Play,       label: "Retry analysis", color: "bg-red-600 hover:bg-red-700" },
};

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

interface RunAnalysisButtonProps {
  analysisKey: string;
  reportId: number;
  contextMessage: string;
}

export function RunAnalysisButton({
  analysisKey,
  reportId,
  contextMessage,
}: RunAnalysisButtonProps) {
  const router = useRouter();
  const { startAnalysis, getAnalysis } = useBackgroundAnalysis();

  const analysis = getAnalysis(analysisKey);
  const status = analysis?.status;

  const handleClick = (e: React.MouseEvent) => {
    e.stopPropagation();

    if (!status || status === "error") {
      const sessionId = startAnalysis(analysisKey, reportId, contextMessage);
      router.push(`/report/${reportId}/assistant?session=${sessionId}`);
      return;
    }

    // running or completed -- navigate to existing session
    router.push(`/report/${reportId}/assistant?session=${analysis.sessionId}`);
  };

  const cfg = STATUS_CONFIG[status ?? "idle"];
  const { Icon, label, color, animate, showLink } = cfg;

  return (
    <button
      type="button"
      className={`inline-flex items-center px-3 py-1.5 text-sm font-medium text-white rounded-md ${color}`}
      onClick={handleClick}
    >
      <Icon className={`h-4 w-4 mr-2 ${animate ? "animate-spin" : ""}`} />
      {label}
      {showLink && <ExternalLink className="h-3 w-3 ml-1.5 opacity-70" />}
    </button>
  );
}
