# ModelForge AI test report

Executed December 3, 2026 on Windows with Python 3.12.10, Node 24.21.0, local Chrome, Docker Engine 29.9.3 and Docker Compose 5.7.0 with Linux containers. The browser used a separate SQLite database per run and actual application APIs. Docker used isolated projects and disposable credentials. All data came from bundled public datasets or generated test samples.

## Backend, frontend and browser

Run Python commands at the repository root. The Python runs used one BLAS and OpenMP thread. Run the npm commands from `frontend`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pip check
$env:MF_DATABASE_URL='sqlite:///./data/audit-results/sqlite-migration.db'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
```

- **Pytest · Exit 0.** 43 passed in 23.95 seconds. Coverage includes parsing and bounds for three file formats, held-out scaler leakage, SMOTE fold isolation and serialization, unseen categories and missing data, multiclass metric comparisons against scikit-learn, undefined regression R², three tuning engines, the built-in supervised catalog, and nine unsupervised estimators. Workflow tests exercised ownership, saved configuration reproduction, request errors, file restrictions, retention, scoped inference and job lifecycle. The test client emitted one upstream Starlette/httpx deprecation warning.
- **Ruff and pip check · Exit 0 each.** All lint checks passed and no installed dependency requirements were broken.
- **Alembic · Exit 0 each.** A new SQLite database migrated to revision `0002_training_timestamps`. The subsequent check detected no pending schema changes. PostgreSQL migration and schema results are below.

```powershell
npm run lint
npm run typecheck
npm test
npm run build
$env:MF_CHROME_PATH='C:/Program Files/Google/Chrome/Application/chrome.exe'
$env:MF_CAPTURE='1'
$env:MF_E2E_RUN='audit-optimized-final'
npm run test:e2e
```

- **ESLint and TypeScript · Exit 0 each.** No findings. The typecheck completed without type errors.
- **Vitest · Exit 0.** Three tests passed.
- **Vite · Exit 0.** The optimized initial JavaScript measures 331.25 kB minified and 106.24 kB gzip, down from 453.55 kB minified and 146.73 kB gzip. The separate Plotly chunk is 1,401.07 kB minified and 471.36 kB gzip and still triggers a build warning. It is requested by the route that uses it.
- **Playwright · Exit 0.** Six tests passed. Two tests each opened all 19 workspace pages, one at 1440 px and one at 390 px, and checked the destination heading, page overflow, HTTP 5xx responses and unhandled browser errors. The classification test uploaded Iris data, previewed preprocessing, trained a classifier, selected a multiclass probability curve, registered a fitted version and made a prediction. It also trained a numeric SMOTE classifier. The regression test uploaded a generated CSV, previewed a feature recipe, trained, checked RMSE and the regression chart, registered a model and verified single and batch inference and CSV download. The remaining tests exercised mobile PCA in Learning Lab and rendered a Plotly violin. Thirteen genuine screenshots were captured.

Individual chart inputs, every available action per page, keyboard-only and screen-reader navigation, and the full matrix of AutoML modes and estimators remain outside this test run. [Browser suites](frontend/e2e) · [Python suites](tests) · [Screenshots](docs/screenshots)

## Docker profiles, migrations, persistence and ML

The two audit projects used disposable localhost port overrides to coexist. The Full project exposed the frontend on 15173, API on 18000, and MLflow on 15000. Portfolio exposed the frontend on 15174 and API on 18100. Its API container was capped at 0.10 CPU and 512 MiB. Database and broker ports stayed private. The project names, overrides and ports below are from the executed commands. For normal setup on an available set of default ports, use the reproducible commands in the [deployment guide](DEPLOYMENT_GUIDE.md).

```powershell
docker compose -p modelforge-audit -f docker-compose.yml -f data/audit-compose.yml --profile full up --detach --build --wait --wait-timeout 180
docker compose -p modelforge-audit -f docker-compose.yml -f data/audit-compose.yml --profile full exec -T backend python -m alembic check
docker compose -p modelforge-audit -f docker-compose.yml -f data/audit-compose.yml --profile full exec -T redis redis-cli ping
.\.venv\Scripts\python.exe infrastructure/compose_smoke.py --project modelforge-audit --compose-file docker-compose.yml --compose-file data/audit-compose.yml --api http://127.0.0.1:18000 --frontend http://127.0.0.1:15173 --mlflow http://127.0.0.1:15000

docker compose -p modelforge-portfolio-audit -f docker-compose.yml -f data/audit-portfolio-compose.yml up --detach --build --wait --wait-timeout 180
docker compose -p modelforge-portfolio-audit -f docker-compose.yml -f data/audit-portfolio-compose.yml exec -T backend python -m alembic check
.\.venv\Scripts\python.exe infrastructure/compose_smoke.py --portfolio --project modelforge-portfolio-audit --compose-file docker-compose.yml --compose-file data/audit-portfolio-compose.yml --api http://127.0.0.1:18100 --frontend http://127.0.0.1:15174
```

- **Full · Exit 0 for startup, migration check, Redis and smoke.** All six services reported healthy. Alembic found no new operations. Redis answered `PONG`. NGINX served a deep SPA link and proxied the healthy PostgreSQL API. Built-in demo inference operated. A real Redis-backed Celery worker picked up a submitted numeric SMOTE job, trained, and persisted status, metrics and model bytes in PostgreSQL. Numeric SHAP contributions summed to the predicted output. The MLflow HTTP API returned the tracked run, and its logged artifact matched the downloaded application artifact byte for byte. An invalid job failed and a queued job stayed cancelled when the worker resumed. After all six services restarted, the dataset, experiment, registry, predictions and MLflow artifact were still available. The API container recorded a peak of 173,780,992 bytes.
- **Portfolio · Exit 0 for startup, migration check and smoke.** All three services reported healthy. Alembic found no new operations. The sample prediction worked. The in-process trainer persisted the SMOTE classifier, and saved records and batch inference remained available after backend and frontend restart. The API container peak was 174,632,960 bytes, about 167 MiB. This is one controlled workload sample under the resource cap.
- **Final frontend image · Exit 0 for each profile.** After the bundle optimization, `docker compose up -d --build --no-deps --wait frontend` rebuilt each project's frontend image. HTTP checks loaded the final entry asset and a deep SPA route on both frontend ports and verified that each API proxy reached PostgreSQL-backed health. A prior Portfolio check served its previous image until it was built in that project.
- **Final backend build context · Exit 0.** `docker compose build backend` for the Full project completed after extending the Docker exclusions for local credentials.
- **Optional estimators · Exit 0.** An isolated `docker exec -i modelforge-audit-backend-1 python -` script fitted XGBoost and LightGBM inside the final Linux image, using the bundled Iris and Diabetes datasets and the normal `train` call. Each model predicted two rows. Iris held-out accuracy was 0.93333 for XGBoost and 0.90000 for LightGBM. Diabetes RMSE was 56.77421 and 51.82508 respectively. LightGBM emitted upstream feature-name warnings when using transformed NumPy arrays. These measurements are smoke-test checks with the configured seed.

Initial attempts revealed a stopped Docker Desktop engine, an HTTP 403 caused by the remapped MLflow host port, and an intermittent connection close while the API restarted. The engine was started, the tracking allowlist was made configurable for the exact test host, and the restart poll now tolerates a transient disconnected socket. The completed runs above include these corrections. Running the workflow on a public host, forced running-worker termination and a high-concurrency soak test remain pending. [Compose smoke script](infrastructure/compose_smoke.py) · [CI workflow](.github/workflows/ci.yml)

## Dependency advisories

```powershell
.\data\audit-venv\Scripts\python.exe -m pip_audit --no-deps --disable-pip -r backend/requirements.lock
.\data\audit-venv\Scripts\python.exe -m pip_audit --no-deps --disable-pip -r backend/requirements-dev.lock
.\data\audit-venv\Scripts\python.exe -m pip_audit --no-deps --disable-pip -r backend/requirements-full.lock
# From frontend
npm audit --json
```

The three final Python scans returned exit 0 with zero known advisories across 51, 58 and 91 audited dependencies respectively. The final npm scan returned exit 0 with zero findings at all severities, including development tools. The scans evaluate the lockfiles against the advisories available on the test date. Upstream base image packages and the MLflow tracking server image require separate image scans. GitHub Actions configuration is present and its checks ran locally. A hosted Actions run and a public deployment remain pending. [Security review](SECURITY_REVIEW.md)
