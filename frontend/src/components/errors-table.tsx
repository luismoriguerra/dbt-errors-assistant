"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Filter } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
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

  const testTypes = [...new Set(summary.by_type.map((t) => t.test_type))];
  const dataLayers = [...new Set(summary.by_layer.map((l) => l.data_layer))];
  const domains = [...new Set(summary.by_domain.map((d) => d.domain))];

  const handleFilterChange = (key: keyof ErrorFilters, value: string) => {
    onFilterChange({
      ...filters,
      [key]: value === "all" ? undefined : value,
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-4 items-center">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-muted-foreground" />
          <span className="text-sm font-medium">Filters:</span>
        </div>

        <Select
          value={filters.status || "all"}
          onValueChange={(v) => handleFilterChange("status", v)}
        >
          <SelectTrigger className="w-[140px]">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Status</SelectItem>
            <SelectItem value="FAIL">FAIL</SelectItem>
            <SelectItem value="ERROR">ERROR</SelectItem>
            <SelectItem value="WARN">WARN</SelectItem>
          </SelectContent>
        </Select>

        <Select
          value={filters.test_type || "all"}
          onValueChange={(v) => handleFilterChange("test_type", v)}
        >
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder="Test Type" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Types</SelectItem>
            {testTypes.map((type) => (
              <SelectItem key={type} value={type}>
                {type}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={filters.data_layer || "all"}
          onValueChange={(v) => handleFilterChange("data_layer", v)}
        >
          <SelectTrigger className="w-[140px]">
            <SelectValue placeholder="Layer" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Layers</SelectItem>
            {dataLayers.map((layer) => (
              <SelectItem key={layer} value={layer}>
                {layer}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={filters.domain || "all"}
          onValueChange={(v) => handleFilterChange("domain", v)}
        >
          <SelectTrigger className="w-[180px]">
            <SelectValue placeholder="Domain" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Domains</SelectItem>
            {domains.slice(0, 20).map((domain) => (
              <SelectItem key={domain} value={domain}>
                {domain}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => onFilterChange({})}
          className="text-muted-foreground"
        >
          Clear All
        </Button>
      </div>

      <div className="text-sm text-muted-foreground">
        Showing {errors.length} errors
      </div>

      <div className="border rounded-lg overflow-hidden">
        <table className="w-full">
          <thead className="bg-muted/50">
            <tr>
              <th className="w-10 px-3 py-3"></th>
              <th className="text-left px-3 py-3 text-sm font-medium">Test Name</th>
              <th className="text-left px-3 py-3 text-sm font-medium w-24">Status</th>
              <th className="text-left px-3 py-3 text-sm font-medium w-24">Rows</th>
              <th className="text-left px-3 py-3 text-sm font-medium w-32">Type</th>
              <th className="text-left px-3 py-3 text-sm font-medium w-24">Layer</th>
              <th className="text-left px-3 py-3 text-sm font-medium w-32">Domain</th>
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
          <div className="py-8 text-center text-muted-foreground">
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
  const statusColors: Record<string, string> = {
    FAIL: "text-red-600 bg-red-50 dark:bg-red-950",
    ERROR: "text-red-600 bg-red-50 dark:bg-red-950",
    WARN: "text-yellow-600 bg-yellow-50 dark:bg-yellow-950",
    PASS: "text-green-600 bg-green-50 dark:bg-green-950",
  };

  return (
    <>
      <tr
        className="hover:bg-muted/50 cursor-pointer transition-colors"
        onClick={onToggle}
      >
        <td className="px-3 py-3">
          {isExpanded ? (
            <ChevronDown className="h-4 w-4 text-muted-foreground" />
          ) : (
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
          )}
        </td>
        <td className="px-3 py-3">
          <span className="text-sm font-mono">{error.test_name}</span>
        </td>
        <td className="px-3 py-3">
          <span
            className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${statusColors[error.status] || ""}`}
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
