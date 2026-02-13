"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, ChevronRight, MessageSquare } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { Button } from "@/components/ui/button";
import { ErrorFiltersBar } from "@/components/error-filters-bar";
import { STATUS_COLORS } from "@/lib/constants";
import type { ErrorRow, ErrorFilters, RunDetail } from "@/types/dbt";

interface ErrorsTableProps {
  errors: ErrorRow[];
  summary: RunDetail["summary"];
  filters: ErrorFilters;
  onFilterChange: (filters: ErrorFilters) => void;
  reportId: number;
}

export function ErrorsTable({
  errors,
  summary,
  filters,
  onFilterChange,
  reportId,
}: ErrorsTableProps) {
  const [expandedRows, setExpandedRows] = useState<Set<number>>(new Set());

  const toggleRow = (resultId: number) => {
    const newExpanded = new Set(expandedRows);
    if (newExpanded.has(resultId)) {
      newExpanded.delete(resultId);
    } else {
      newExpanded.add(resultId);
    }
    setExpandedRows(newExpanded);
  };

  return (
    <div className="space-y-4">
      <ErrorFiltersBar
        summary={summary}
        filters={filters}
        onFilterChange={onFilterChange}
        errorCount={errors.length}
      />

      <div className="border rounded-lg overflow-hidden">
        <table className="w-full" role="grid" aria-label="Error details">
          <thead className="bg-muted/50">
            <tr>
              <th scope="col" className="w-10 px-3 py-3">
                <span className="sr-only">Expand</span>
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium">
                Test Name
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-24">
                Status
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-24">
                Rows
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-32">
                Type
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-24">
                Layer
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-32">
                Domain
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {errors.map((error) => (
              <ErrorTableRow
                key={error.result_id}
                error={error}
                isExpanded={expandedRows.has(error.result_id)}
                onToggle={() => toggleRow(error.result_id)}
                reportId={reportId}
              />
            ))}
          </tbody>
        </table>

        {errors.length === 0 && (
          <div className="py-8 text-center text-muted-foreground" role="status">
            No errors match the current filters
          </div>
        )}
      </div>
    </div>
  );
}

interface ErrorTableRowProps {
  error: ErrorRow;
  isExpanded: boolean;
  onToggle: () => void;
  reportId: number;
}

function buildErrorContextMessage(error: ErrorRow): string {
  const lines = ["Please review this dbt test failure and help me debug it:", ""];
  lines.push(`- **Test:** ${error.test_name}`);
  lines.push(`- **Status:** ${error.status}`);
  if (error.failure_count != null) {
    lines.push(`- **Rows:** ${error.failure_count}`);
  }
  if (error.model_name) {
    lines.push(`- **Model:** ${error.model_name}`);
  }
  if (error.error_detail?.source_file) {
    lines.push(`- **Source File:** ${error.error_detail.source_file}`);
  }
  if (error.error_detail?.failure_config) {
    lines.push(`- **Failure Config:** ${error.error_detail.failure_config}`);
  }
  if (error.error_detail?.compiled_sql) {
    lines.push(`- **Compiled SQL:** ${error.error_detail.compiled_sql}`);
  }
  if (error.error_detail?.error_message) {
    lines.push(`- **Error Message:** ${error.error_detail.error_message}`);
  }
  return lines.join("\n");
}

function ErrorTableRow({ error, isExpanded, onToggle, reportId }: ErrorTableRowProps) {
  const router = useRouter();

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onToggle();
    }
  };

  const handleAskAssistant = (e: React.MouseEvent) => {
    e.stopPropagation();
    const message = buildErrorContextMessage(error);
    const encoded = encodeURIComponent(message);
    router.push(`/report/${reportId}/assistant?autoMessage=${encoded}`);
  };

  return (
    <>
      <tr
        className="hover:bg-muted/50 cursor-pointer transition-colors"
        onClick={onToggle}
        onKeyDown={handleKeyDown}
        tabIndex={0}
        role="row"
        aria-expanded={isExpanded}
      >
        <td className="px-3 py-3">
          {isExpanded ? (
            <ChevronDown className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          ) : (
            <ChevronRight className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          )}
        </td>
        <td className="px-3 py-3">
          <span className="text-sm font-mono">{error.test_name}</span>
        </td>
        <td className="px-3 py-3">
          <span
            className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${STATUS_COLORS[error.status] || ""}`}
          >
            {error.status}
          </span>
        </td>
        <td className="px-3 py-3 text-sm">
          {error.failure_count?.toLocaleString() || "-"}
        </td>
        <td className="px-3 py-3 text-sm text-muted-foreground">
          {error.test_type || "-"}
        </td>
        <td className="px-3 py-3 text-sm text-muted-foreground">
          {error.data_layer || "-"}
        </td>
        <td className="px-3 py-3 text-sm text-muted-foreground">
          {error.domain || "-"}
        </td>
      </tr>

      <AnimatePresence>
        {isExpanded && error.error_detail && (
          <tr>
            <td colSpan={7} className="p-0">
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
              >
                {/* Error details content */}
                <div className="bg-muted/30 px-6 py-4 space-y-3">
                  {error.error_detail.source_file && (
                    <div>
                      <span className="text-xs font-medium text-muted-foreground">
                        Source File:
                      </span>
                      <p className="text-sm font-mono mt-1">
                        {error.error_detail.source_file}
                      </p>
                    </div>
                  )}

                  {error.error_detail.failure_config && (
                    <div>
                      <span className="text-xs font-medium text-muted-foreground">
                        Failure Config:
                      </span>
                      <p className="text-sm mt-1">
                        {error.error_detail.failure_config}
                      </p>
                    </div>
                  )}

                  {error.error_detail.compiled_sql && (
                    <div>
                      <span className="text-xs font-medium text-muted-foreground">
                        Compiled SQL:
                      </span>
                      <p className="text-sm font-mono mt-1 bg-background p-2 rounded border overflow-x-auto">
                        {error.error_detail.compiled_sql}
                      </p>
                    </div>
                  )}

                  {error.error_detail.error_message && (
                    <div>
                      <span className="text-xs font-medium text-muted-foreground">
                        Error Message:
                      </span>
                      <p className="text-sm mt-1 text-destructive">
                        {error.error_detail.error_message}
                      </p>
                    </div>
                  )}

                  {error.model_name && (
                    <div>
                      <span className="text-xs font-medium text-muted-foreground">
                        Model:
                      </span>
                      <p className="text-sm font-mono mt-1">{error.model_name}</p>
                    </div>
                  )}
                </div>

                {/* Actions bar */}
                <div className="bg-gray-100 border-t px-6 py-3 flex justify-start gap-2">
                  <button
                    type="button"
                    className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 rounded-md"
                    onClick={handleAskAssistant}
                  >
                    <MessageSquare className="h-4 w-4 mr-2" />
                    Ask assistant
                  </button>
                </div>
              </motion.div>
            </td>
          </tr>
        )}
      </AnimatePresence>
    </>
  );
}
