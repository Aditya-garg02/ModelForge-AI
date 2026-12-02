import { defineConfig } from '@playwright/test'
import { resolve } from 'node:path'

const python = process.env.MF_E2E_PYTHON || (process.platform === 'win32'
  ? '.venv\\Scripts\\python.exe' : '.venv/bin/python')
const fixtureId = process.env.MF_E2E_RUN || Date.now().toString()
const dbPath = resolve('../data', 'e2e-' + fixtureId + '.db').replaceAll('\\', '/')

export default defineConfig({
  testDir: './e2e',
  timeout: 50000,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:5175',
    viewport: { width: 1440, height: 1000 },
    contextOptions: { reducedMotion: 'reduce' },
    launchOptions: process.env.MF_CHROME_PATH ? { executablePath: process.env.MF_CHROME_PATH } : {},
  },
  webServer: [
    {
      command: `"${python}" -m alembic upgrade head && "${python}" -m uvicorn backend.app.main:app --port 8015`,
      cwd: '..',
      url: 'http://127.0.0.1:8015/api/health',
      env: { MF_DATABASE_URL: 'sqlite:///' + dbPath, MF_SEED_DEMO: 'true', MF_PROFILE: 'demo',
        MF_MLFLOW_URI: '', OPENBLAS_NUM_THREADS: '1', OMP_NUM_THREADS: '1', MKL_NUM_THREADS: '1' },
      timeout: 75000,
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5175 --strictPort',
      url: 'http://127.0.0.1:5175',
      env: { MF_PROXY_TARGET: 'http://127.0.0.1:8015' },
      timeout: 40000,
    },
  ],
})
