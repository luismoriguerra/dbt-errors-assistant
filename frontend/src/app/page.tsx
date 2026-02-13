"use client";

import { useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";

import { UploadForm } from "@/components/upload-form";
import { ParserInfo } from "@/components/parser-info";
import { RunSummaryCards } from "@/components/run-summary-cards";
import { RunsList } from "@/components/runs-list";
import { Button } from "@/components/ui/button";
import type { RunSummary } from "@/types/dbt";

export default function HomePage() {
  const [lastUpload, setLastUpload] = useState<RunSummary | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const handleUploadComplete = (summary: RunSummary) => {
    setLastUpload(summary);
    setRefreshKey((prev) => prev + 1);
  };

  return (
    <div className="container mx-auto px-4 py-8 max-w-6xl">
      <header className="text-center mb-12">
        <h1 className="text-4xl font-bold mb-4">DBT Debug Agent</h1>
        <p className="text-lg text-muted-foreground">
          Upload and analyze your dbt build logs to identify and debug errors
        </p>
      </header>

      <section className="mb-12">
        <h2 className="text-xl font-semibold mb-4">Upload Log File</h2>
        <UploadForm onUploadComplete={handleUploadComplete} />
        <ParserInfo />
      </section>

      {lastUpload && (
        <motion.section
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-12"
        >
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-semibold">Latest Upload Summary</h2>
            <Button asChild>
              <Link href={`/report/${lastUpload.run_id}`}>View Full Report</Link>
            </Button>
          </div>
          <RunSummaryCards summary={lastUpload} />
        </motion.section>
      )}

      <section>
        <RunsList refreshKey={refreshKey} />
      </section>
    </div>
  );
}
