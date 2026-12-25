import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

test('quality reports, task confirmation, and guest workspace reset', async ({ page }) => {
  await page.goto('/workspace/datasets')
  await expect(page.getByRole('heading', { name: 'Data quality guidance' })).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download quality report' }).click()
  expect((await download).suggestedFilename()).toBe('data-quality.json')
  await page.getByRole('link', { name: 'Train a model', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Use suggested task' })).toBeVisible()
  await page.getByRole('button', { name: 'Use suggested task' }).click()
  await page.getByRole('button', { name: 'Apply preprocessing template' }).click()
  await page.goto('/workspace/settings')
  const previousToken = await page.evaluate(() => localStorage.getItem('modelforge-session'))
  await page.getByLabel('Type workspace name to confirm · Guest Workspace').fill('Guest Workspace')
  await page.getByRole('button', { name: 'Permanently reset guest workspace' }).click()
  await expect(page.getByRole('button', { name: 'Start a guest workspace' })).toBeVisible()
  await page.getByRole('button', { name: 'Start a guest workspace' }).click()
  await expect(page.getByRole('heading', { name: 'Settings', exact: true })).toBeVisible()
  expect(await page.evaluate(() => localStorage.getItem('modelforge-session'))).not.toBe(previousToken)
  await page.getByRole('link', { name: 'Overview', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Overview', exact: true })).toBeVisible()
  await page.goto('/workspace/datasets')
  await expect(page.getByRole('heading', { name: 'Data quality guidance' })).toBeVisible()
})

test('landing and workspace forms meet automated accessibility rules', async ({ page }) => {
  for (const path of ['/', '/workspace/datasets', '/workspace/settings', '/workspace/learning']) {
    await page.goto(path)
    await expect(page.getByRole('main')).toBeVisible()
    await expect(page.locator('main .skeletons')).toHaveCount(0)
    const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze()
    expect(results.violations, path + JSON.stringify(results.violations.map((row) => ({
      rule: row.id, elements: row.nodes.map((node) => node.target),
    })))).toEqual([])
  }
})
