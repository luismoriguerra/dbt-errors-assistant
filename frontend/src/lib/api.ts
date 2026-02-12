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

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:7777";

/**
 * Upload a dbt log file for parsing
 */
export async function uploadLog(file: File): Promise<RunSummary> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/api/upload-logs`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || "Failed to upload log file");
  }

  return response.json();
}

/**
 * Get all uploaded runs
 */
export async function getRuns(): Promise<Run[]> {
  const response = await fetch(`${API_BASE_URL}/api/runs`);

  if (!response.ok) {
    throw new Error("Failed to fetch runs");
  }

  const data = await response.json();
  return data.runs;
}

/**
 * Get a single run with full summary
 */
export async function getRun(runId: number): Promise<RunDetail> {
  const response = await fetch(`${API_BASE_URL}/api/runs/${runId}`);

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error(`Run ${runId} not found`);
    }
    throw new Error("Failed to fetch run");
  }

  return response.json();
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

  const url = `${API_BASE_URL}/api/runs/${runId}/errors${params.toString() ? `?${params.toString()}` : ""}`;
  const response = await fetch(url);

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error(`Run ${runId} not found`);
    }
    throw new Error("Failed to fetch errors");
  }

  return response.json();
}
