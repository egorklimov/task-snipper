import { expect, test } from '@playwright/test'

test('request a project report and see its results', async ({ page }) => {
  // Given a selected workspace
  await page.goto('/#/organizations/1/projects')
  await page.getByRole('navigation', { name: 'Workspace', exact: true }).getByRole('link', { name: 'Analytics' }).click()

  // When requesting a report with the default filters
  await page.getByRole('link', { name: 'New report' }).click()
  await page.getByRole('button', { name: 'Request report' }).click()

  // Then the project totals are shown
  await expect(page.getByRole('heading', { name: 'Project totals' })).toBeVisible()
  await expect(page.getByText('Platform', { exact: true }).first()).toBeVisible()
})
