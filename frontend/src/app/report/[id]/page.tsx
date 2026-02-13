"use client";

import { useEffect, useState } from "react";
import { use } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ChevronDown, Loader2, MessageSquare } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { RunMetadataCard } from "@/components/run-metadata-card";
import { BreakdownCharts } from "@/components/breakdown-charts";
import { ErrorsTable } from "@/components/errors-table";
import { ErrorsByModelTable } from "@/components/errors-by-model-table";
import { getRun, getRunErrors } from "@/lib/api";
import type { RunDetail, ErrorRow, ErrorFilters } from "@/types/dbt";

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

      <div className="space-y-8">
        <Collapsible defaultOpen>
          <Card>
            <CollapsibleTrigger asChild>
              <CardHeader className="group cursor-pointer select-none hover:bg-muted/50 transition-colors">
                <CardTitle className="flex items-center justify-between">
                  Run Metadata
                  <ChevronDown className="h-5 w-5 text-muted-foreground transition-transform duration-200 group-data-[state=closed]:-rotate-90" />
                </CardTitle>
              </CardHeader>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <CardContent>
                <RunMetadataCard run={run} />
              </CardContent>
            </CollapsibleContent>
          </Card>
        </Collapsible>

        <Collapsible defaultOpen>
          <Card>
            <CollapsibleTrigger asChild>
              <CardHeader className="group cursor-pointer select-none hover:bg-muted/50 transition-colors">
                <CardTitle className="flex items-center justify-between">
                  Error Breakdown
                  <ChevronDown className="h-5 w-5 text-muted-foreground transition-transform duration-200 group-data-[state=closed]:-rotate-90" />
                </CardTitle>
              </CardHeader>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <CardContent>
                <BreakdownCharts summary={run.summary} />
              </CardContent>
            </CollapsibleContent>
          </Card>
        </Collapsible>

        <Collapsible defaultOpen>
          <Card>
            <CollapsibleTrigger asChild>
              <CardHeader className="group cursor-pointer select-none hover:bg-muted/50 transition-colors">
                <CardTitle className="flex items-center justify-between">
                  Errors Grouped by Models
                  <ChevronDown className="h-5 w-5 text-muted-foreground transition-transform duration-200 group-data-[state=closed]:-rotate-90" />
                </CardTitle>
              </CardHeader>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <CardContent className={isErrorsLoading ? "opacity-50 pointer-events-none" : ""}>
                <ErrorsByModelTable errors={errors} />
              </CardContent>
            </CollapsibleContent>
          </Card>
        </Collapsible>

        <Collapsible defaultOpen>
          <Card>
            <CollapsibleTrigger asChild>
              <CardHeader className="group cursor-pointer select-none hover:bg-muted/50 transition-colors">
                <CardTitle className="flex items-center justify-between">
                  <span className="flex items-center gap-2">
                    Error Details
                    {isErrorsLoading && <Loader2 className="h-4 w-4 animate-spin" />}
                  </span>
                  <ChevronDown className="h-5 w-5 text-muted-foreground transition-transform duration-200 group-data-[state=closed]:-rotate-90" />
                </CardTitle>
              </CardHeader>
            </CollapsibleTrigger>
            <CollapsibleContent>
              <CardContent className={isErrorsLoading ? "opacity-50" : ""}>
                <ErrorsTable
                  errors={errors}
                  summary={run.summary}
                  filters={filters}
                  onFilterChange={handleFilterChange}
                />
              </CardContent>
            </CollapsibleContent>
          </Card>
        </Collapsible>
      </div>
    </div>
  );
}
