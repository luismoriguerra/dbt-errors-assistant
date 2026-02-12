"use client";

import {
  FileText,
  Target,
  Clock,
  Timer,
  CheckCircle2,
  XCircle,
  AlertTriangle,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { RunDetail } from "@/types/dbt";

interface RunMetadataCardProps {
  run: RunDetail;
}

export function RunMetadataCard({ run }: RunMetadataCardProps) {
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2 text-muted-foreground mb-1">
            <FileText className="h-4 w-4" />
            <span className="text-xs">Log File</span>
          </div>
          <p className="font-medium text-sm truncate" title={run.log_file}>
            {run.log_file}
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2 text-muted-foreground mb-1">
            <Target className="h-4 w-4" />
            <span className="text-xs">Target</span>
          </div>
          <p className="font-medium text-sm">{run.dbt_target || "-"}</p>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2 text-muted-foreground mb-1">
            <Clock className="h-4 w-4" />
            <span className="text-xs">Imported</span>
          </div>
          <p className="font-medium text-sm">
            {run.imported_at
              ? new Date(run.imported_at).toLocaleDateString()
              : "-"}
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-4">
          <div className="flex items-center gap-2 text-muted-foreground mb-1">
            <Timer className="h-4 w-4" />
            <span className="text-xs">Duration</span>
          </div>
          <p className="font-medium text-sm">
            {run.execution_secs
              ? `${Math.round(run.execution_secs / 60)}m ${Math.round(run.execution_secs % 60)}s`
              : "-"}
          </p>
        </CardContent>
      </Card>

      <Card className="bg-green-50 dark:bg-green-950">
        <CardContent className="p-4">
          <div className="flex items-center gap-2 text-green-600 mb-1">
            <CheckCircle2 className="h-4 w-4" />
            <span className="text-xs">Passed</span>
          </div>
          <p className="font-bold text-xl text-green-600">{run.total_pass}</p>
        </CardContent>
      </Card>

      <Card className="bg-red-50 dark:bg-red-950">
        <CardContent className="p-4">
          <div className="flex items-center gap-2 text-red-600 mb-1">
            <XCircle className="h-4 w-4" />
            <span className="text-xs">Failed/Errors</span>
          </div>
          <p className="font-bold text-xl text-red-600">
            {(run.total_fail || 0) + (run.total_error || 0)}
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
