"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, ChevronRight, MessageSquare } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { STATUS_COLORS } from "@/lib/constants";
import type { ErrorRow } from "@/types/dbt";

interface ModelGroup {
  modelName: string;
  errors: ErrorRow[];
  errorCount: number;
  totalFailingRows: number;
  statuses: string[];
  testTypes: string[];
}

interface ErrorsByModelTableProps {
  errors: ErrorRow[];
  reportId: number;
}

export function ErrorsByModelTable({ errors, reportId }: ErrorsByModelTableProps) {
  const [expandedModels, setExpandedModels] = useState<Set<string>>(new Set());

  const modelGroups = useMemo(() => {
    const grouped = new Map<string, ErrorRow[]>();

    for (const error of errors) {
      const key = error.model_name || "Unknown";
      const existing = grouped.get(key) || [];
      existing.push(error);
      grouped.set(key, existing);
    }

    const groups: ModelGroup[] = Array.from(grouped.entries()).map(
      ([modelName, modelErrors]) => ({
        modelName,
        errors: modelErrors,
        errorCount: modelErrors.length,
        totalFailingRows: modelErrors.reduce(
          (sum, e) => sum + (e.failure_count || 0),
          0
        ),
        statuses: [...new Set(modelErrors.map((e) => e.status))],
        testTypes: [
          ...new Set(
            modelErrors.map((e) => e.test_type).filter(Boolean) as string[]
          ),
        ],
      })
    );

    groups.sort((a, b) => b.errorCount - a.errorCount);
    return groups;
  }, [errors]);

  const toggleModel = (modelName: string) => {
    const next = new Set(expandedModels);
    if (next.has(modelName)) {
      next.delete(modelName);
    } else {
      next.add(modelName);
    }
    setExpandedModels(next);
  };

  return (
    <div className="space-y-2">
      <div className="text-sm text-muted-foreground">
        {modelGroups.length} models with errors
      </div>

      <div className="border rounded-lg overflow-hidden">
        <table className="w-full" role="grid" aria-label="Errors grouped by model">
          <thead className="bg-muted/50">
            <tr>
              <th scope="col" className="w-10 px-3 py-3">
                <span className="sr-only">Expand</span>
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium">
                Model Name
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-28">
                Error Count
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-32">
                Failing Rows
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium w-40">
                Statuses
              </th>
              <th scope="col" className="text-left px-3 py-3 text-sm font-medium">
                Test Types
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {modelGroups.map((group) => (
              <ModelGroupRow
                key={group.modelName}
                group={group}
                isExpanded={expandedModels.has(group.modelName)}
                onToggle={() => toggleModel(group.modelName)}
                reportId={reportId}
              />
            ))}
          </tbody>
        </table>

        {modelGroups.length === 0 && (
          <div className="py-8 text-center text-muted-foreground">
            No model errors to display
          </div>
        )}
      </div>
    </div>
  );
}

interface ModelGroupRowProps {
  group: ModelGroup;
  isExpanded: boolean;
  onToggle: () => void;
  reportId: number;
}

function buildModelContextMessage(group: ModelGroup): string {
  const lines = ["Please review these dbt test failures for this model and help me debug them:", ""];
  lines.push(`- **Model:** ${group.modelName}`);
  lines.push(`- **Error Count:** ${group.errorCount}`);
  lines.push(`- **Total Failing Rows:** ${group.totalFailingRows.toLocaleString()}`);
  lines.push(`- **Statuses:** ${group.statuses.join(", ")}`);
  lines.push(`- **Test Types:** ${group.testTypes.join(", ")}`);
  lines.push("");
  lines.push("**Failing Tests:**");
  for (const error of group.errors) {
    lines.push(`- ${error.test_name} (${error.status}, ${error.failure_count?.toLocaleString() || 0} rows)`);
  }
  return lines.join("\n");
}

function ModelGroupRow({ group, isExpanded, onToggle, reportId }: ModelGroupRowProps) {
  const router = useRouter();

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onToggle();
    }
  };

  const handleAskAssistant = (e: React.MouseEvent) => {
    e.stopPropagation();
    const message = buildModelContextMessage(group);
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
          <span className="text-sm font-mono font-medium">
            {group.modelName}
          </span>
        </td>
        <td className="px-3 py-3 text-sm">{group.errorCount}</td>
        <td className="px-3 py-3 text-sm">
          {group.totalFailingRows.toLocaleString()}
        </td>
        <td className="px-3 py-3">
          <div className="flex gap-1 flex-wrap">
            {group.statuses.map((status) => (
              <span
                key={status}
                className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${STATUS_COLORS[status] || ""}`}
              >
                {status}
              </span>
            ))}
          </div>
        </td>
        <td className="px-3 py-3 text-sm text-muted-foreground">
          {group.testTypes.join(", ") || "-"}
        </td>
      </tr>

      <AnimatePresence>
        {isExpanded && (
          <tr>
            <td colSpan={6} className="p-0">
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
              >
                <div className="bg-muted/30">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b border-muted">
                        <th className="text-left px-6 py-2 text-xs font-medium text-muted-foreground">
                          Test Name
                        </th>
                        <th className="text-left px-3 py-2 text-xs font-medium text-muted-foreground w-24">
                          Status
                        </th>
                        <th className="text-left px-3 py-2 text-xs font-medium text-muted-foreground w-24">
                          Rows
                        </th>
                        <th className="text-left px-3 py-2 text-xs font-medium text-muted-foreground w-32">
                          Type
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-muted">
                      {group.errors.map((error) => (
                        <tr key={error.result_id}>
                          <td className="px-6 py-2">
                            <span className="text-sm font-mono">
                              {error.test_name}
                            </span>
                          </td>
                          <td className="px-3 py-2">
                            <span
                              className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${STATUS_COLORS[error.status] || ""}`}
                            >
                              {error.status}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-sm">
                            {error.failure_count?.toLocaleString() || "-"}
                          </td>
                          <td className="px-3 py-2 text-sm text-muted-foreground">
                            {error.test_type || "-"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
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
