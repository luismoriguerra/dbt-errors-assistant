"use client";

import { useEffect, useState } from "react";
import { use } from "react";
import Link from "next/link";
import { ArrowLeft, Loader2, MessageSquare } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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

  const [run, setRun] = useState<RunDetail | null>(null);
  const [errors, setErrors] = useState<ErrorRow[]>([]);
  const [filters, setFilters] = useState<ErrorFilters>({});
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      setIsLoading(true);
      try {
        const runData = await getRun(runId);
        setRun(runData);

        const errorsData = await getRunErrors(runId, filters);
        setErrors(errorsData.errors);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load data");
      } finally {
        setIsLoading(false);
      }
    };

    fetchData();
  }, [runId, filters]);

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
            <Link href="/">
              <Button variant="outline" className="mt-4">
                <ArrowLeft className="h-4 w-4 mr-2" />
                Back to Home
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!run) {
    return null;
  }

  return (
    <div className="container mx-auto px-4 py-8 max-w-7xl">
      <div className="flex items-center gap-4 mb-8">
        <Link href="/">
          <Button variant="outline" size="sm">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back
          </Button>
        </Link>
        <h1 className="text-2xl font-bold">Run Report</h1>
        <div className="ml-auto">
          <Link href={`/report/${id}/assistant`}>
            <Button variant="default" size="sm">
              <MessageSquare className="h-4 w-4 mr-2" />
              Ask Assistant
            </Button>
          </Link>
        </div>
      </div>

      <div className="space-y-8">
        <RunMetadataCard run={run} />

        <Card>
          <CardHeader>
            <CardTitle>Error Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            <BreakdownCharts summary={run.summary} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Errors Grouped by Models</CardTitle>
          </CardHeader>
          <CardContent>
            <ErrorsByModelTable errors={errors} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Error Details</CardTitle>
          </CardHeader>
          <CardContent>
            <ErrorsTable
              errors={errors}
              summary={run.summary}
              filters={filters}
              onFilterChange={handleFilterChange}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
