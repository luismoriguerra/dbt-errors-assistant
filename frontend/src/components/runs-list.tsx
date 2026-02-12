"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { FileText, Clock, ExternalLink, Loader2 } from "lucide-react";
import { motion } from "framer-motion";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { getRuns } from "@/lib/api";
import type { Run } from "@/types/dbt";

interface RunsListProps {
  refreshKey?: number;
}

export function RunsList({ refreshKey }: RunsListProps) {
  const [runs, setRuns] = useState<Run[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchRuns = async () => {
      setIsLoading(true);
      try {
        const data = await getRuns();
        setRuns(data);
      } catch (error) {
        console.error("Failed to fetch runs:", error);
      } finally {
        setIsLoading(false);
      }
    };

    fetchRuns();
  }, [refreshKey]);

  if (isLoading) {
    return (
      <Card>
        <CardContent className="flex items-center justify-center py-8">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </CardContent>
      </Card>
    );
  }

  if (runs.length === 0) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-muted-foreground">
          <FileText className="h-12 w-12 mx-auto mb-4 opacity-50" />
          <p>No runs uploaded yet</p>
          <p className="text-sm">Upload a dbt log file to get started</p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Previous Runs</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {runs.map((run, index) => (
            <motion.div
              key={run.run_id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
            >
              <div className="flex items-center justify-between p-4 rounded-lg border bg-card hover:bg-accent/50 transition-colors">
                <div className="flex items-center gap-4">
                  <FileText className="h-5 w-5 text-muted-foreground" />
                  <div>
                    <p className="font-medium">{run.log_file}</p>
                    <div className="flex items-center gap-4 text-sm text-muted-foreground">
                      {run.imported_at && (
                        <span className="flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          {new Date(run.imported_at).toLocaleString()}
                        </span>
                      )}
                      {run.dbt_target && (
                        <span>Target: {run.dbt_target}</span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  <div className="flex items-center gap-2 text-sm">
                    <span className="text-green-600">{run.total_pass} pass</span>
                    <span className="text-red-600">{run.total_fail} fail</span>
                    <span className="text-yellow-600">{run.total_warn} warn</span>
                  </div>
                  <Link href={`/report/${run.run_id}`}>
                    <Button variant="outline" size="sm">
                      View Report
                      <ExternalLink className="h-3 w-3 ml-1" />
                    </Button>
                  </Link>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
