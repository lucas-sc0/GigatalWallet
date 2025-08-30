import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  retries: process.env.CI ? 2 : 0,
  timeout: 30_000,
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'on-first-retry',
  },
  // Create the HTML report folder Playwright will write to
  reporter: [['html', { outputFolder: 'playwright-report', open: 'never' }], ['github']],
  // Let Playwright start your preview server for CI
  webServer: {
    command: 'npm run build && npx vite preview --port 5173 --strictPort',
    port: 5173,
    reuseExistingServer: !process.env.CI,   // helps locally
    timeout: 60_000,
  },
});
