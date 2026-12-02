import { expect, test } from '@playwright/test'

test('filter tasks, open details, and keep a comment after reload', async ({ page }) => {
  // Given a project with an existing task
  await page.goto('/#/organizations/1/projects/1')

  // When filtering and adding a comment to the matching task
  await page.getByRole('searchbox', { name: 'Search by task title' }).fill('access permissions')
  await expect(page.getByRole('link', { name: 'Verify task creation' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Agree on the access permissions model' }).click()
  const details = page.getByRole('region', { name: 'Task details', exact: true })
  const note = 'Verify workspace permissions before release.'
  await details.getByPlaceholder('Write a comment').fill(note)
  await details.getByRole('button', { name: 'Post comment' }).click()
  await expect(details.getByText(note)).toBeVisible()

  // Then the task and saved comment return on reload
  await page.reload()
  await expect(details.getByRole('heading', { name: 'Agree on the access permissions model' })).toBeVisible()
  await expect(details.getByText(note)).toBeVisible()
})
