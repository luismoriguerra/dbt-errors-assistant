/**
 * Shared constants for the DBT Debug Agent frontend
 */

// API configuration
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:7777";

// Status colors for error tables
export const STATUS_COLORS: Record<string, string> = {
  FAIL: "text-red-600 bg-red-50 dark:bg-red-950",
  ERROR: "text-red-600 bg-red-50 dark:bg-red-950",
  WARN: "text-yellow-600 bg-yellow-50 dark:bg-yellow-950",
  PASS: "text-green-600 bg-green-50 dark:bg-green-950",
};

// Chart configuration
export const CHART_COLORS = [
  "hsl(var(--primary))",
  "hsl(var(--destructive))",
  "hsl(210, 40%, 60%)",
  "hsl(150, 40%, 50%)",
  "hsl(45, 70%, 50%)",
  "hsl(280, 40%, 60%)",
  "hsl(0, 0%, 50%)",
];

export const CHART_HEIGHT = 200;
export const PIE_OUTER_RADIUS = 60;
export const MAX_DOMAINS_SHOWN = 10;
export const MAX_DOMAIN_OPTIONS = 20;

// Input limits
export const MAX_TEXTAREA_HEIGHT = 200;
export const MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024; // 50MB

// Animation
export const MAX_ANIMATION_DELAY_ITEMS = 20;

// Assistant suggestions
export const DEFAULT_SUGGESTIONS = [
  "Summarize the failures in this run",
  "Which models have the most errors?",
  "Show me the compiled SQL for failing tests",
  "What are the most common error types?",
];
