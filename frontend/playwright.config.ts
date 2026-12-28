import { defineConfig } from '@playwright/test'
export default defineConfig({
 testDir: './e2e', testMatch: ['workbench.spec.ts', 'tracking.spec.ts', 'preparation.spec.ts'], timeout: 30000, retries: 0,
 use: { baseURL: 'http://127.0.0.1:5178', trace: 'retain-on-failure', screenshot: 'only-on-failure' },
 webServer: { command: 'npm run dev -- --host 127.0.0.1 --port 5178 --strictPort', url: 'http://127.0.0.1:5178', reuseExistingServer: !process.env.CI },
 projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
})
