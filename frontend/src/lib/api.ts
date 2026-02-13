/**
 * API client for the DBT Debug Agent backend
 */

import type {
  Run,
  RunSummary,
  RunDetail,
  ErrorRow,
  ErrorFilters,
} from "@/types/dbt";
import type { AgentDetails, PaginatedSessions } from "@/types/agent";
import { apiFetch, ApiError } from "@/lib/fetch";
import { API_BASE_URL } from "@/lib/constants";

// Re-export types for consumers
export type { SessionEntry, AgentDetails, PaginatedSessions } from "@/types/agent";
export { ApiError } from "@/lib/fetch";

/**
 * Upload a dbt log file for parsing
 */
export async function uploadLog(file: File): Promise<RunSummary> {
  const formData = new FormData();
  formData.append("file", file);

  // Use direct fetch for FormData uploads (apiFetch assumes JSON)
  const response = await fetch(`${API_BASE_URL}/api/upload-logs`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    let detail: string | undefined;
    try {
      const errorBody = await response.json();
      detail = errorBody.detail || errorBody.message;
    } catch {
      // Response body is not JSON
    }
    throw new ApiError(
      detail || "Failed to upload log file",
      response.status,
      detail
    );
  }

  return response.json();
}

/**
 * Get all uploaded runs
 */
export async function getRuns(): Promise<Run[]> {
  const data = await apiFetch<{ runs: Run[] }>("/api/runs");
  return data.runs;
}

/**
 * Get a single run with full summary
 */
export async function getRun(runId: number): Promise<RunDetail> {
  return apiFetch<RunDetail>(`/api/runs/${runId}`);
}

/**
 * Get errors for a run with optional filtering
 */
export async function getRunErrors(
  runId: number,
  filters?: ErrorFilters
): Promise<{ run_id: number; errors: ErrorRow[]; total: number }> {
  const params = new URLSearchParams();
  if (filters?.status) params.append("status", filters.status);
  if (filters?.test_type) params.append("test_type", filters.test_type);
  if (filters?.data_layer) params.append("data_layer", filters.data_layer);
  if (filters?.domain) params.append("domain", filters.domain);

  const queryString = params.toString();
  const path = `/api/runs/${runId}/errors${queryString ? `?${queryString}` : ""}`;
  return apiFetch(path);
}

// ---------------------------------------------------------------------------
// AgentOS API functions
// ---------------------------------------------------------------------------

/**
 * List agents available in AgentOS
 */
export async function getAgents(): Promise<AgentDetails[]> {
  return apiFetch<AgentDetails[]>("/agents");
}

/**
 * Get sessions for an agent filtered by report ID (paginated).
 * Uses the custom /api/report-sessions endpoint which intersects
 * our mapping table with AgentOS session data.
 */
export async function getAgentSessions(
  agentId: string,
  reportId: number,
  limit = 10,
  offset = 0
): Promise<PaginatedSessions> {
  return apiFetch<PaginatedSessions>(
    `/api/report-sessions/${reportId}?limit=${limit}&offset=${offset}`
  );
}

/**
 * Register a session → report mapping so future loads
 * of this report's assistant only show relevant sessions.
 */
export async function createSessionReportMapping(
  sessionId: string,
  reportId: number
): Promise<void> {
  await apiFetch("/api/report-sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, report_id: reportId }),
  });
}

/**
 * Delete a session from AgentOS
 */
export async function deleteSession(sessionId: string): Promise<void> {
  await apiFetch(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}
