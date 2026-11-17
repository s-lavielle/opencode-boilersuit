import { defineConfig, devices } from '@playwright/test';
import { target } from './support/env';

/**
 * Config multi-environnements : la cible est résolue par support/env.ts
 * (E2E_ENV / BASE_URL) avec le garde-fou production. Une config fausse
 * échoue ici, avant le premier test.
 */
export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: target.baseURL,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [
    // Prépare l'état d'authentification (à adapter au projet).
    { name: 'setup', testMatch: /.*\.setup\.ts/ },
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        storageState: '.auth/user.json',
      },
      dependencies: ['setup'],
    },
  ],
});
