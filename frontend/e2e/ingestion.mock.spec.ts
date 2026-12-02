import { expect, test } from '@playwright/test'

test('show the source and destination on the form and after import', async ({ page }) => {
  // Given an existing TaskSnipper workspace and a YouTrack source
  await page.goto('/#/imports/new')
  const route = page.getByRole('region', { name: 'Import route' })
  await route.getByLabel('Provider').selectOption('youtrack')
  await route.getByRole('radio', { name: 'Engineering YouTrack' }).check()
  await route.getByRole('radio', { name: 'Use existing organization' }).check()
  await route.getByLabel('TaskSnipper organization').selectOption({ label: 'North Studio' })
  await expect(route.getByRole('heading', { name: 'From YouTrack' })).toBeVisible()
  await expect(route.getByRole('heading', { name: 'To TaskSnipper' })).toBeVisible()

  // When starting the import
  await page.getByRole('button', { name: 'Start import' }).click()

  // Then both sides of the route survive the URL change and a reload
  await expect(page.getByRole('heading', { name: 'Complete' })).toBeVisible()
  await page.reload()
  await expect(route.getByText('Engineering YouTrack')).toBeVisible()
  await expect(route.getByText('North Studio')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Open organization' })).toBeVisible()
})
