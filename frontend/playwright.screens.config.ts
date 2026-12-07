// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

import { defineConfig, devices } from "@playwright/test";

/** The dashboard's screens for the review (Phase 44 batch 5, decision 2):
 * `just quickstart`, then `just screens`. The same stack, sign-in and seeds
 * as the e2e journeys (playwright.config.ts), and a spec of its own in
 * screens/, outside the journeys' testDir, so `just e2e` never runs it. */
export default defineConfig({
  testDir: "./screens",
  globalSetup: "./e2e/global-setup.ts",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: !!process.env.CI,
  timeout: 30 * 60_000,
  reporter: [["list"]],
  use: {
    baseURL: process.env.CULPRIT_E2E_BASE_URL ?? "http://localhost",
    trace: "off",
    screenshot: "off",
    ...devices["Desktop Chrome"],
  },
});
