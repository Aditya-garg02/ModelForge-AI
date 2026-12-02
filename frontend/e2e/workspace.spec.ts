import { expect, test } from '@playwright/test'

test('landing, workspace, dataset upload, evaluation, registration, and prediction', async ({ page, request }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /from raw data to/i })).toBeVisible()
  if (process.env.MF_CAPTURE) await page.screenshot({ path: '../docs/screenshots/landing.png', fullPage: true, animations: 'disabled' })
  await page.getByRole('link', { name: 'Launch Workspace' }).click()
  await expect(page.getByRole('heading', { name: 'Overview', exact: true })).toBeVisible()
  await expect(page.getByText('System operational')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Model performance' })).toBeVisible()
  if (process.env.MF_CAPTURE) {
    await expect(page.getByText('Includes sample runs')).toBeVisible()
    // Recharts schedules its drawing work in JavaScript after the data arrives.
    await page.waitForTimeout(1700)
    await page.screenshot({ path: '../docs/screenshots/workspace.png', fullPage: true, animations: 'disabled' })
  }
  await page.getByRole('link', { name: 'Upload dataset' }).click()
  const token = await page.evaluate(() => localStorage.getItem('modelforge-session'))
  const samples = await request.get('/api/datasets', { headers: { Authorization: 'Bearer ' + token } })
  const data = (await samples.json()).find((item: { name: string }) => item.name === 'Iris')
  const download = await request.get('/api/datasets/versions/' + data.version_id + '/download',
    { headers: { Authorization: 'Bearer ' + token } })
  await page.getByLabel('Upload dataset file').setInputFiles({ name: 'Iris Workflow.csv', mimeType: 'text/csv', buffer: await download.body() })
  await expect(page.getByRole('heading', { name: 'Iris Workflow' })).toBeVisible()
  await page.getByLabel('Target column').selectOption('target')
  await expect(page.getByText('Target saved', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Train a model' }).click()
  await page.getByRole('combobox', { name: 'Algorithm', exact: true }).selectOption('logistic')
  await page.getByRole('button', { name: 'Start training' }).click()
  await page.getByRole('link', { name: 'View evaluation' }).click({ timeout: 25000 })
  await expect(page.getByRole('heading', { name: 'Logistic Regression', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Confusion matrix' })).toBeVisible()
  if (process.env.MF_CAPTURE) {
    await expect(page.locator('.toast')).toHaveCount(0, { timeout: 6000 })
    await page.screenshot({ path: '../docs/screenshots/evaluation.png', fullPage: true, animations: 'disabled' })
  }
  await page.getByRole('link', { name: 'Try prediction' }).click()
  for (const [name, value] of [['sepal length (cm)', '5.1'], ['sepal width (cm)', '3.5'],
    ['petal length (cm)', '1.4'], ['petal width (cm)', '0.2']]) {
    await page.getByRole('spinbutton', { name, exact: true }).fill(value)
  }
  await page.getByRole('button', { name: 'Predict', exact: true }).click()
  await expect(page.locator('.prediction-value')).toHaveText('setosa')
  await page.goBack()
  await page.getByRole('link', { name: 'Register model' }).click()
  await page.getByLabel('Model name').fill('Iris Browser Model')
  await page.getByRole('button', { name: 'Register model' }).click()
  await expect(page.getByRole('heading', { name: 'Iris Browser Model' })).toBeVisible()
  await page.getByRole('link', { name: 'Deploy version' }).click()
  await page.getByRole('button', { name: 'Activate', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Iris Browser Model API' })).toBeVisible()
  await page.getByRole('link', { name: 'Prediction Studio', exact: true }).click()
  await page.getByRole('button', { name: 'Use an Iris example' }).click()
  await page.getByRole('button', { name: 'Predict', exact: true }).click()
  await expect(page.locator('.prediction-value')).toHaveText('setosa')
})

test('mobile navigation and learning lab', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/workspace')
  await expect(page.getByRole('heading', { name: 'Overview', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('link', { name: 'ML Learning Lab', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'ML Learning Lab', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'PCA', exact: true }).click()
  await expect(page.getByText('Variance retained along this direction', { exact: false })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
  if (process.env.MF_CAPTURE) await page.screenshot({ path: '../docs/screenshots/learning-mobile.png', fullPage: true, animations: 'disabled' })
})

test('numeric exploration switches to a violin plot', async ({ page }) => {
  await page.goto('/workspace/explore')
  await expect(page.getByRole('heading', { name: 'Descriptive statistics' })).toBeVisible()
  await page.getByLabel('Distribution chart').selectOption('violin')
  const plot = page.getByRole('img', { name: /violin plot/ })
  await expect(plot.locator('.violinlayer')).toBeVisible({ timeout: 15000 })
})
