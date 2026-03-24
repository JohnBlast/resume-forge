import { describe, it, expect, beforeAll } from "vitest";

/**
 * Regression test: LLM-calling API endpoints must have extended timeouts.
 *
 * The default axios timeout is 30s, but LLM calls routinely take 60–120s.
 * If an endpoint uses the default timeout, the frontend disconnects while the
 * backend keeps processing → the user retries → credits are burned twice.
 *
 * We verify the source code to ensure all LLM-calling endpoints have explicit
 * timeout overrides >= 120s.
 */

/** Parse a JS numeric literal that may use underscores (e.g. 180_000 → 180000). */
function parseJSNumber(raw: string): number {
  return parseInt(raw.replace(/_/g, ""), 10);
}

/**
 * Find the timeout value for a given endpoint path segment in the source.
 * Scans the source for `<endpoint>` and looks for `timeout:` within the next
 * 300 characters (covers the same function call block).
 */
function findTimeoutForEndpoint(src: string, endpoint: string): number | null {
  const idx = src.indexOf(endpoint);
  if (idx === -1) return null;
  const slice = src.slice(idx, idx + 300);
  const match = slice.match(/timeout:\s*([\d_]+)/);
  if (!match) return null;
  return parseJSNumber(match[1]);
}

const LLM_ENDPOINTS = [
  "/generate",
  "/check",
  "/review",
  "/consistency-check",
  "/improve-bullet",
  "/verify-gap-addressed",
];

const MIN_LLM_TIMEOUT_MS = 120_000;

describe("API timeout configuration", () => {
  let applicationsSrc: string;

  beforeAll(async () => {
    const fs = await import("fs");
    const path = await import("path");
    applicationsSrc = fs.readFileSync(
      path.resolve(__dirname, "./applications.ts"),
      "utf-8"
    );
  });

  for (const endpoint of LLM_ENDPOINTS) {
    it(`${endpoint} has timeout >= ${MIN_LLM_TIMEOUT_MS}ms`, () => {
      const timeout = findTimeoutForEndpoint(applicationsSrc, endpoint);
      expect(timeout, `No timeout found near ${endpoint}`).not.toBeNull();
      expect(timeout!).toBeGreaterThanOrEqual(MIN_LLM_TIMEOUT_MS);
    });
  }

  it("default axios client timeout is <= 30s (so overrides are necessary)", async () => {
    const fs = await import("fs");
    const path = await import("path");
    const clientSrc = fs.readFileSync(
      path.resolve(__dirname, "./client.ts"),
      "utf-8"
    );
    const match = clientSrc.match(/timeout:\s*([\d_]+)/);
    expect(match).not.toBeNull();
    const defaultTimeout = parseJSNumber(match![1]);
    expect(defaultTimeout).toBeLessThanOrEqual(30_000);
  });
});
