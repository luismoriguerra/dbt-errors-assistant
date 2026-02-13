import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { apiFetch, ApiError, formatFileSize } from "@/lib/fetch";

describe("formatFileSize", () => {
  it("should format bytes correctly", () => {
    expect(formatFileSize(500)).toBe("500 B");
    expect(formatFileSize(1024)).toBe("1.0 KB");
    expect(formatFileSize(1536)).toBe("1.5 KB");
    expect(formatFileSize(1024 * 1024)).toBe("1.0 MB");
    expect(formatFileSize(1024 * 1024 * 1024)).toBe("1.0 GB");
  });
});

describe("ApiError", () => {
  it("should create error with status and detail", () => {
    const error = new ApiError("Test error", 404, "Not found");
    expect(error.message).toBe("Test error");
    expect(error.status).toBe(404);
    expect(error.detail).toBe("Not found");
    expect(error.name).toBe("ApiError");
  });
});

describe("apiFetch", () => {
  const originalFetch = global.fetch;

  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    global.fetch = originalFetch;
    vi.useRealTimers();
  });

  it("should make a successful GET request", async () => {
    const mockData = { test: "data" };
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: new Headers({ "content-length": "100" }),
      json: () => Promise.resolve(mockData),
    });

    const result = await apiFetch("/test");
    expect(result).toEqual(mockData);
  });

  it("should throw ApiError on non-ok response", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      json: () => Promise.resolve({ detail: "Not found" }),
    });

    await expect(apiFetch("/test")).rejects.toThrow(ApiError);
  });
});
