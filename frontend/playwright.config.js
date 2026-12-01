import { defineConfig, devices } from '@playwright/test'

// End-to-end tests run against a running bench site (they do not start one).
//   E2E_BASE_URL   site URL, default http://127.0.0.1:8013
//   E2E_USER / E2E_PASSWORD, or E2E_SID   how to log in (a user with the programme office role)
// Each test creates its own campus and term and deletes them afterwards.
export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1, // one Frappe session, records created in order
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://127.0.0.1:8013',
    ...devices['Desktop Chrome'],
    viewport: { width: 1280, height: 800 },
    trace: 'retain-on-failure',
  },
})
