import { expect, test } from '@playwright/test'

const pages = [
  ['Overview', 'workspace'], ['Dataset Studio', 'dataset-studio'], ['Data Explorer', 'data-explorer'],
  ['Preprocessing Studio', 'preprocessing-studio'], ['Feature Engineering', 'feature-engineering'], ['Model Training', 'model-training'],
  ['AutoML Studio', 'automl-studio'], ['Hyperparameter Optimization', ''], ['Model Evaluation', ''],
  ['Explainable AI', 'explainable-ai'], ['Experiment Tracker', 'experiment-tracker'], ['Model Registry', 'model-registry'],
  ['Prediction Studio', 'prediction-studio'], ['Deployment Center', 'deployment-center'], ['Model Monitoring', 'monitoring'], ['Reports', ''],
  ['ML Learning Lab', 'learning-lab'], ['Documentation', ''], ['Settings', ''],
] as const

for (const device of [{ mode: 'desktop', width: 1440, height: 1000 }, { mode: 'mobile', width: 390, height: 844 }]) {
  test(`all 19 workspace pages open on ${device.mode}`, async ({ page }) => {
    test.setTimeout(90000)
    await page.setViewportSize(device)
    const errors: string[] = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('response', (response) => {
      if (response.url().includes('/api/') && response.status() >= 500) {
        errors.push(`${response.status()} ${new URL(response.url()).pathname}`)
      }
    })
    await page.goto('/workspace')
    const nav = page.getByRole('navigation', { name: 'Workspace navigation' })
    for (const [title, screenshot] of pages) {
      if (device.mode === 'mobile') await page.getByRole('button', { name: 'Open navigation' }).click()
      await nav.getByRole('link', { name: title, exact: true }).click()
      await expect(page.getByRole('main').getByRole('heading', { name: title, level: 1, exact: true })).toBeVisible()
      await expect(page.locator('main .skeletons')).toHaveCount(0)
      await expect(page.getByRole('main').getByRole('alert')).toHaveCount(0)
      expect(await page.evaluate(() => document.documentElement.scrollWidth), title).toBe(device.width)
      if (!process.env.MF_CAPTURE || device.mode !== 'desktop' || !screenshot || screenshot === 'workspace') continue
      if (title === 'Preprocessing Studio' || title === 'Feature Engineering' || title === 'AutoML Studio') {
        const dataset = page.getByRole('combobox', { name: 'Dataset', exact: true })
        await dataset.selectOption({ label: 'Iris · v1 · sample' })
        if (title === 'Preprocessing Studio' || title === 'Feature Engineering') {
          if (title === 'Feature Engineering') await page.getByRole('combobox', { name: 'Feature selector', exact: true }).selectOption('kbest')
          await page.getByRole('button', { name: 'Preview preprocessing' }).click()
          await expect(page.getByText('Output shape')).toBeVisible()
        } else {
          await page.getByRole('button', { name: 'Start training' }).click()
          await expect(page.getByRole('link', { name: 'View evaluation' })).toBeVisible({ timeout: 20000 })
        }
      }
      if (title === 'Prediction Studio') {
        await page.getByRole('button', { name: 'Use an Iris example' }).click()
        await page.getByRole('button', { name: 'Predict', exact: true }).click()
        await expect(page.locator('.prediction-value')).toHaveText('setosa')
      }
      if (title === 'ML Learning Lab') {
        await page.getByRole('button', { name: 'PCA', exact: true }).click()
        await expect(page.getByText('Variance retained along this direction', { exact: false })).toBeVisible()
      }
      await expect(page.locator('.toast')).toHaveCount(0, { timeout: 6500 })
      await page.mouse.move(2, 2)
      await page.screenshot({ path: `../docs/screenshots/${screenshot}.png`, fullPage: true, animations: 'disabled' })
    }
    expect(errors).toEqual([])
  })
}

test('regression upload, recipe, training, registry, and batch prediction', async ({ page }) => {
  const csv = 'x,z,target\n' + Array.from({ length: 100 }, (_, i) => `${i},${i % 4},${3 * i + 1}`).join('\n')
  await page.goto('/workspace/datasets?upload=1')
  const upload = page.waitForResponse((response) => response.url().endsWith('/api/datasets') && response.status() === 201)
  await page.getByLabel('Upload dataset file').setInputFiles({
    name: 'Browser regression.csv', mimeType: 'text/csv', buffer: Buffer.from(csv),
  })
  const dataset = await (await upload).json()
  await expect(page.getByRole('heading', { name: 'Browser regression', exact: true })).toBeVisible()
  await page.getByLabel('Target column').selectOption('target')
  await expect(page.getByText('Target saved', { exact: true })).toBeVisible()
  await page.goto(`/workspace/preprocessing?dataset=${dataset.version_id}`)
  await page.getByRole('combobox', { name: 'Task', exact: true }).selectOption('regression')
  await page.getByRole('button', { name: 'Preview preprocessing' }).click()
  await expect(page.getByText('Output shape')).toBeVisible()
  await page.getByRole('link', { name: 'Use this recipe in training' }).click()
  await page.getByRole('combobox', { name: 'Algorithm', exact: true }).selectOption('linear')
  await page.getByRole('button', { name: 'Start training' }).click()
  await page.getByRole('link', { name: 'View evaluation' }).click({ timeout: 25000 })
  const run = new URL(page.url()).searchParams.get('run')
  await expect(page.getByRole('heading', { name: 'Actual vs. predicted' })).toBeVisible()
  await page.getByRole('link', { name: 'Register model' }).click()
  await page.getByLabel('Model name').fill('Browser regression model')
  await page.getByRole('button', { name: 'Register model' }).click()
  await expect(page.getByRole('heading', { name: 'Browser regression model', exact: true })).toBeVisible()
  await page.goto(`/workspace/predict?run=${run}`)
  await page.getByRole('spinbutton', { name: 'x', exact: true }).fill('12')
  await page.getByRole('spinbutton', { name: 'z', exact: true }).fill('0')
  await page.getByRole('button', { name: 'Predict', exact: true }).click()
  await expect.poll(async () => Number(await page.locator('.prediction-value').textContent())).toBeCloseTo(37)
  await page.getByLabel('Batch CSV').setInputFiles({
    name: 'observations.csv', mimeType: 'text/csv', buffer: Buffer.from('x,z\n12,0\n20,0\n'),
  })
  await page.getByRole('button', { name: 'Run batch' }).click()
  await expect(page.getByText(/^2 rows ·/)).toBeVisible()
  const exported = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download results' }).click()
  expect((await exported).suggestedFilename()).toBe('modelforge-predictions.csv')
})
