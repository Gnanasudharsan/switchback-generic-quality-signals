import { defineConfig, devices } from "@playwright/test";

// Production checks (Phase 8): every page on desktop and mobile, in light and dark color schemes.
// BASE_URL defaults to the production site; set it to test a preview or a local build.
const BASE_URL = process.env.BASE_URL ?? "https://switchback-signals.vercel.app";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  retries: 1,
  reporter: [["list"], ["json", { outputFile: "test-results/production.json" }]],
  use: { baseURL: BASE_URL },
  projects: [
    { name: "desktop-light", use: { ...devices["Desktop Chrome"], colorScheme: "light" } },
    { name: "desktop-dark", use: { ...devices["Desktop Chrome"], colorScheme: "dark" } },
    { name: "mobile-light", use: { ...devices["Pixel 7"], colorScheme: "light" } },
    { name: "mobile-dark", use: { ...devices["Pixel 7"], colorScheme: "dark" } },
  ],
});
