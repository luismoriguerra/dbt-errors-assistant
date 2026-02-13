import { describe, it, expect } from "vitest";
import {
  API_BASE_URL,
  STATUS_COLORS,
  CHART_COLORS,
  MAX_FILE_SIZE_BYTES,
  DEFAULT_SUGGESTIONS,
} from "@/lib/constants";

describe("constants", () => {
  it("should export API_BASE_URL", () => {
    expect(API_BASE_URL).toBeDefined();
    expect(typeof API_BASE_URL).toBe("string");
  });

  it("should export STATUS_COLORS with expected keys", () => {
    expect(STATUS_COLORS).toBeDefined();
    expect(STATUS_COLORS.FAIL).toBeDefined();
    expect(STATUS_COLORS.ERROR).toBeDefined();
    expect(STATUS_COLORS.WARN).toBeDefined();
    expect(STATUS_COLORS.PASS).toBeDefined();
  });

  it("should export CHART_COLORS as array", () => {
    expect(Array.isArray(CHART_COLORS)).toBe(true);
    expect(CHART_COLORS.length).toBeGreaterThan(0);
  });

  it("should export MAX_FILE_SIZE_BYTES as 50MB", () => {
    expect(MAX_FILE_SIZE_BYTES).toBe(50 * 1024 * 1024);
  });

  it("should export DEFAULT_SUGGESTIONS as array", () => {
    expect(Array.isArray(DEFAULT_SUGGESTIONS)).toBe(true);
    expect(DEFAULT_SUGGESTIONS.length).toBeGreaterThan(0);
  });
});
