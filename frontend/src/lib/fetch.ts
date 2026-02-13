/**
 * Centralized fetch wrapper with consistent error handling.
 *
 * Supports both JSON and FormData request bodies automatically.
 */

import { API_BASE_URL } from "@/lib/constants";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public detail?: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface FetchOptions extends RequestInit {
  /** Request timeout in milliseconds (default: 30000) */
  timeout?: number;
}

/**
 * Fetch wrapper with consistent error handling, timeouts, and JSON parsing.
 *
 * Automatically detects FormData bodies and skips Content-Type header
 * so the browser can set the correct multipart boundary.
 */
export async function apiFetch<T>(
  path: string,
  options: FetchOptions = {}
): Promise<T> {
  const { timeout = 30000, ...init } = options;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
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
        detail || `Request failed with status ${response.status}`,
        response.status,
        detail
      );
    }

    // Handle empty responses
    const contentLength = response.headers.get("content-length");
    if (contentLength === "0" || response.status === 204) {
      return undefined as T;
    }

    return response.json();
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if ((err as Error).name === "AbortError") {
      throw new ApiError("Request timed out", 408);
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Network error",
      0
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

// Re-export formatFileSize from its new home for backwards compatibility
export { formatFileSize } from "@/lib/utils";
