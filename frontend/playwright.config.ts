import { defineConfig, devices } from '@playwright/test'

const restUrl = process.env.PLAYWRIGHT_REST_URL
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE
const mockUrl = 'http://127.0.0.1:4178'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: 'list',
  use: {
    ...devices['Desktop Chrome'],
    launchOptions: { executablePath },
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop', testMatch: '**/*.mock.spec.ts', use: { baseURL: mockUrl } },
    { name: 'mobile', testMatch: '**/navigation.mock.spec.ts', use: { ...devices['Pixel 7'], baseURL: mockUrl } },
    ...(restUrl ? [{ name: 'rest', testMatch: '**/*.rest.spec.ts', use: { baseURL: restUrl } }] : []),
  ],
  webServer: {
    command: 'pnpm exec vite --host 127.0.0.1 --port 4178 --strictPort',
    url: mockUrl,
    env: { VITE_TASKSNIPPER_MODE: 'mock' },
    reuseExistingServer: !process.env.CI,
  },
})
