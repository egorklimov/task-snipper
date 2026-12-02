import { expect, test } from '@playwright/test'

test('sign in and reopen a project in the seeded workspace', async ({ page }) => {
  // Given the public entry point and a local demo administrator
  await page.goto('/')
  await page.getByLabel('Email').fill(process.env.PLAYWRIGHT_REST_EMAIL ?? 'admin@org-1.com')
  await page.getByLabel('Password').fill(process.env.PLAYWRIGHT_REST_PASSWORD ?? 'pass')

  // When signing in through FastAPI and opening the project
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByRole('link', { name: 'Demo Workspace Alpha', exact: true }).click()
  await page.getByRole('link', { name: /^Audit Workspace/ }).click()

  // Then the browser session survives a reload, and sign-out closes access
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Audit Workspace' })).toBeVisible()
  await page.getByRole('button', { name: 'Sign out', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
})
