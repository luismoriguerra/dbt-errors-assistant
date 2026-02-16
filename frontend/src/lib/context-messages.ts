/**
 * Shared context message builders for the "Ask assistant" / "Run analysis"
 * buttons in error and model tables.
 */

import type { ErrorRow } from "@/types/dbt";

// Re-export the ModelGroup shape for convenience (kept minimal to avoid coupling)
export interface ModelGroup {
  modelName: string;
  errors: ErrorRow[];
  errorCount: number;
  totalFailingRows: number;
  statuses: string[];
  testTypes: string[];
}

/** Build a context message for a single dbt error. */
export function buildErrorContextMessage(error: ErrorRow): string {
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

/** Build a context message for all errors in a model group. */
export function buildModelContextMessage(group: ModelGroup): string {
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
