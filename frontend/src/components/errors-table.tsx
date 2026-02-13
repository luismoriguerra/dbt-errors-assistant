"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { ErrorFiltersBar } from "@/components/error-filters-bar";
import { STATUS_COLORS } from "@/lib/constants";
import type { ErrorRow, ErrorFilters, RunDetail } from "@/types/dbt";

interface ErrorsTableProps {
  errors: ErrorRow[];
  summary: RunDetail["summary"];
  filters: ErrorFilters;
  onFilterChange: (filters: ErrorFilters) => void;
}

export function ErrorsTable({
  errors,
  summary,
  filters,
  onFilterChange,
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
}

function ErrorTableRow({ error, isExpanded, onToggle }: ErrorTableRowProps) {
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onToggle();
    }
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
            <td colSpan={7} className="bg-muted/30 px-6 py-4">
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="space-y-3"
              >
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
              </motion.div>
            </td>
          </tr>
        )}
      </AnimatePresence>
    </>
  );
}
