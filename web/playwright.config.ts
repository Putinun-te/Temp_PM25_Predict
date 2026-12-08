import { defineConfig, devices } from "@playwright/test";

// Browser smoke tests of the built site (npm run build first). The pages read a
// fixed copy of the data branch from e2e/fixtures, so the checks do not depend
// on today's forecast or on the network.
const port = 4173;
const base = process.env.NEXT_PUBLIC_BASE_PATH || "";

export default defineConfig({
  testDir: "e2e",
  testMatch: "**/*.e2e.ts",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: {
    baseURL: `http://localhost:${port}${base}/`,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "node e2e/serve.mjs",
    url: `http://localhost:${port}${base}/`,
    env: { PORT: String(port) },
    reuseExistingServer: !process.env.CI,
  },
});
