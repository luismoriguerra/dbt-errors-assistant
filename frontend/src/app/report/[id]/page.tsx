"use client";

import { useEffect, useMemo, useState } from "react";
import { use } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, Loader2, MessageSquare, CheckCircle, AlertTriangle, ExternalLink, Activity } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { CollapsibleCard } from "@/components/ui/collapsible-card";
import { RunMetadataCard } from "@/components/run-metadata-card";
import { BreakdownCharts } from "@/components/breakdown-charts";
import { ErrorsTable } from "@/components/errors-table";
import { ErrorsByModelTable } from "@/components/errors-by-model-table";
import { getRun, getRunErrors } from "@/lib/api";
import { formatRelativeTime } from "@/lib/utils";
import { useBackgroundAnalysis, type Analysis } from "@/contexts/background-analysis-context";
import type { RunDetail, ErrorRow, ErrorFilters } from "@/types/dbt";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatAnalysisKey(key: string): string {
  if (key.startsWith("error-")) return `Error #${key.slice(6)}`;
  if (key.startsWith("model-")) return `Model: ${key.slice(6)}`;
  return key;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

interface ReportPageProps {
  params: Promise<{ id: string }>;
}

export default function ReportPage({ params }: ReportPageProps) {
  const { id } = use(params);
  const runId = parseInt(id, 10);

  if (isNaN(runId)) {
    notFound();
  }

  const [run, setRun] = useState<RunDetail | null>(null);
  const [errors, setErrors] = useState<ErrorRow[]>([]);
  const [filters, setFilters] = useState<ErrorFilters>({});
  const [isLoading, setIsLoading] = useState(true);
  const [isErrorsLoading, setIsErrorsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { analyses } = useBackgroundAnalysis();
  const reportAnalyses = useMemo(() => {
    const list: Analysis[] = [];
    for (const a of analyses.values()) {
      if (a.reportId === runId) list.push(a);
    }
    list.sort((a, b) => b.startedAt - a.startedAt);
    return list;
  }, [analyses, runId]);

  // Fetch run data once
  useEffect(() => {
    let cancelled = false;
    const fetchRun = async () => {
      setIsLoading(true);
      try {
        const [runData, errorsData] = await Promise.all([
          getRun(runId),
          getRunErrors(runId, filters),
        ]);
        if (!cancelled) {
          setRun(runData);
          setErrors(errorsData.errors);
        }
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : "Failed to load data";
          setError(message);
          toast.error(message);
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };
    fetchRun();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId]);

  // Re-fetch errors only when filters change (skip initial load)
  useEffect(() => {
    if (isLoading) return; // Skip during initial load

    let cancelled = false;
    const fetchErrors = async () => {
      setIsErrorsLoading(true);
      try {
        const errorsData = await getRunErrors(runId, filters);
        if (!cancelled) setErrors(errorsData.errors);
      } catch (err) {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : "Failed to load errors";
          // Don't set error state, just show toast for filter errors
          toast.error(message);
        }
      } finally {
        if (!cancelled) setIsErrorsLoading(false);
      }
    };
    fetchErrors();
    return () => { cancelled = true; };
  }, [runId, filters, isLoading]);

  const handleFilterChange = (newFilters: ErrorFilters) => {
    setFilters(newFilters);
  };

  if (isLoading) {
    return (
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        <div className="flex items-center justify-center py-20">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        <Card>
          <CardContent className="py-8 text-center">
            <p className="text-destructive">{error}</p>
            <Button variant="outline" className="mt-4" asChild>
              <Link href="/">
                <ArrowLeft className="h-4 w-4 mr-2" />
                Back to Home
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!run) {
    return (
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        <Card>
          <CardContent className="py-8 text-center">
            <p className="text-muted-foreground">Run not found</p>
            <Button variant="outline" className="mt-4" asChild>
              <Link href="/">
                <ArrowLeft className="h-4 w-4 mr-2" />
                Back to Home
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8 max-w-7xl">
      <div className="flex items-center gap-4 mb-8">
        <Button variant="outline" size="sm" asChild>
          <Link href="/">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back
          </Link>
        </Button>
        <h1 className="text-2xl font-bold">Run Report</h1>
        <div className="ml-auto">
          <Button variant="default" size="sm" asChild>
            <Link href={`/report/${id}/assistant`}>
              <MessageSquare className="h-4 w-4 mr-2" />
              Ask Assistant
            </Link>
          </Button>
        </div>
      </div>

      {/* Background analyses for this report */}
      {reportAnalyses.length > 0 && (
        <Card className="mb-8">
          <CardContent className="py-4">
            <div className="flex items-center gap-2 mb-3">
              <Activity className="h-4 w-4 text-primary" />
              <h3 className="text-sm font-semibold">Background Analyses</h3>
              {reportAnalyses.some((a) => a.status === "running") && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 dark:bg-amber-900/30 px-2 py-0.5 text-xs font-medium text-amber-700 dark:text-amber-400">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  In progress
                </span>
              )}
            </div>
            <ul className="divide-y divide-border rounded-lg border">
              {reportAnalyses.map((a) => (
                <li key={a.key}>
                  <Link
                    href={`/report/${id}/assistant?session=${a.sessionId}`}
                    className="flex items-center justify-between gap-3 px-3 py-2.5 hover:bg-muted/50 transition-colors group"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      {a.status === "running" && (
                        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-amber-500" />
                      )}
                      {a.status === "completed" && (
                        <CheckCircle className="h-4 w-4 shrink-0 text-green-500" />
                      )}
                      {a.status === "error" && (
                        <AlertTriangle className="h-4 w-4 shrink-0 text-red-500" />
                      )}
                      <span className="text-sm truncate">{formatAnalysisKey(a.key)}</span>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-xs text-muted-foreground">
                        {formatRelativeTime(a.startedAt)}
                      </span>
                      <ExternalLink className="h-3.5 w-3.5 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      <div className="space-y-8">
        <CollapsibleCard title="Run Metadata">
          <RunMetadataCard run={run} />
        </CollapsibleCard>

        <CollapsibleCard title="Error Breakdown">
          <BreakdownCharts summary={run.summary} />
        </CollapsibleCard>

        <CollapsibleCard
          title="Errors Grouped by Models"
          contentClassName={isErrorsLoading ? "opacity-50 pointer-events-none" : ""}
        >
          <ErrorsByModelTable errors={errors} reportId={runId} />
        </CollapsibleCard>

        <CollapsibleCard
          title={
            <span className="flex items-center gap-2">
              Error Details
              {isErrorsLoading && <Loader2 className="h-4 w-4 animate-spin" />}
            </span>
          }
          contentClassName={isErrorsLoading ? "opacity-50" : ""}
        >
          <ErrorsTable
            errors={errors}
            summary={run.summary}
            filters={filters}
            onFilterChange={handleFilterChange}
            reportId={runId}
          />
        </CollapsibleCard>
      </div>
    </div>
  );
}
