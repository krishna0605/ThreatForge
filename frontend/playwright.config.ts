import { defineConfig, devices } from '@playwright/test';

/**
 * Browser tests: the built site in real browsers, with sample answers in place of the backend.
 * `npm run build` first, then `npm run test:browser`.
 */
const PORT = 3211;
const desktop = { viewport: { width: 1280, height: 800 } };

export default defineConfig({
  testDir: './e2e',
  outputDir: './.playwright/results',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never', outputFolder: '.playwright/report' }]] : 'line',
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    contextOptions: { reducedMotion: 'reduce' },
    screenshot: 'only-on-failure',
    trace: 'on-first-retry',
  },
  projects: [
    { name: 'chrome', use: { ...devices['Desktop Chrome'], ...desktop } },
    { name: 'firefox', use: { ...devices['Desktop Firefox'], ...desktop }, grepInvert: /@once/ },
    { name: 'safari', use: { ...devices['Desktop Safari'], ...desktop }, grepInvert: /@once/ },
    { name: 'phone', use: { ...devices['Pixel 7'] }, grepInvert: /@once/ },
  ],
  webServer: {
    command: 'node scripts/serve-build.mjs',
    env: { PORT: String(PORT) },
    url: `http://127.0.0.1:${PORT}`,
    reuseExistingServer: !process.env.CI,
  },
});
