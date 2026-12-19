import { defineConfig } from '@playwright/test'
export default defineConfig({
 outputDir: './test-results-live', testDir: './e2e', testMatch: 'live.spec.ts', timeout: 600000, workers: 1,
 use: { baseURL: process.env.JOBPILOT_LIVE_URL || 'http://127.0.0.1:8765', video: 'on', screenshot: 'on', viewport: { width: 1440, height: 1000 } },
 projects: [{ name: 'live-chromium', use: { browserName: 'chromium' } }],
})
