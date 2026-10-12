import { defineConfig } from '@playwright/test'
process.env.PLAYWRIGHT_BROWSERS_PATH ||= 'E:/Software_after2026/Playwright'
export default defineConfig({ testDir: './e2e', timeout: 60000, workers: 1, use: { baseURL: 'http://127.0.0.1:8000', viewport: { width: 1440, height: 1050 }, trace: 'retain-on-failure', screenshot: 'only-on-failure' }, reporter: [['list'], ['html', { open: 'never' }]] })
