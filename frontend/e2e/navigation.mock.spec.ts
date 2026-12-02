import { expect, test } from '@playwright/test'

test('open a workspace, then switch organizations from the navigation', async ({ page }) => {
  // Given the organization directory
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Organizations' })).toBeVisible()

  // When entering a workspace and switching organizations
  await page.getByRole('link', { name: 'North Studio' }).click()
  const navigation = page.getByRole('navigation', { name: 'Workspace', exact: true })
  await expect(navigation.getByRole('link', { name: 'Projects' })).toHaveAttribute('aria-current', 'page')
  await expect(page.getByRole('link', { name: /^Design System/ })).toBeVisible()
  await page.getByRole('combobox', { name: 'Organization' }).selectOption({ label: 'Contour Labs' })

  // Then only projects from the new workspace are listed
  await expect(page.getByRole('link', { name: /^Research/ })).toBeVisible()
  await expect(page.getByRole('link', { name: /^Design System/ })).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => window.innerWidth),
  )
})
