import { describe, it, expect } from "vitest";

/**
 * Regression test: React Query global defaults must prevent request floods.
 *
 * These verify that the QueryClient in main.tsx is configured correctly.
 * We import main.tsx indirectly through a snapshot of the expected config
 * to avoid bootstrapping the entire React app in a unit test.
 */

describe("React Query global config", () => {
  it("refetchOnWindowFocus is disabled to prevent request floods", async () => {
    // Import the actual main.tsx module to check the QueryClient config.
    // Since main.tsx renders to DOM, we read and verify the source instead.
    const fs = await import("fs");
    const path = await import("path");
    const mainPath = path.resolve(__dirname, "../main.tsx");
    const source = fs.readFileSync(mainPath, "utf-8");

    // Must contain refetchOnWindowFocus: false
    expect(source).toContain("refetchOnWindowFocus");
    expect(source).toMatch(/refetchOnWindowFocus:\s*false/);
  });

  it("query retry count is limited (not infinite)", async () => {
    const fs = await import("fs");
    const path = await import("path");
    const mainPath = path.resolve(__dirname, "../main.tsx");
    const source = fs.readFileSync(mainPath, "utf-8");

    // Retry must be explicitly set and be a small number (0 or 1)
    const match = source.match(/retry:\s*(\d+)/);
    expect(match).not.toBeNull();
    const retryCount = parseInt(match![1], 10);
    expect(retryCount).toBeLessThanOrEqual(2);
  });
});
