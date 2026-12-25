# ModelForge AI test report

## Current completion pass · December 25, 2026

- Base: 89 pytest tests passed, one optional UMAP test skipped; Ruff passed.
- Linux Full ML: 60 tests passed, including actual UMAP, model serialization, all supervised selection metrics and grid/random/Optuna combinations.
- Frontend lint, type checking, three unit tests and production build passed. Ten Playwright tests passed in 1.6 minutes, including calibration, independent reviewer actions, threshold activation, API playground and delivered drift notices.
- SQLite and real PostgreSQL migrated to c7fc7e9ad057 and passed Alembic drift checks.
- Actual Redis/Celery, MLflow REST/UI, byte-identical artifact mirroring and database/session/model persistence across service restarts passed.
- PostgreSQL custom-format backup restored into a fresh database with matching counts/model bytes. The streaming age-encrypted fixture also restored to a new isolated database: 6 datasets, 6 experiments, 30,151 model-artifact bytes, revision c7fc7e9ad057.
- DVC repro completed the attributed public Iris stage and generated dvc.lock. Accuracy was 0.9333333333333333 with the recorded seed/configuration.
- Four exact Python locks and the npm lock passed advisory audits. Portfolio, Full/worker, tracking, frontend, PostgreSQL and Redis all passed the high/critical image scans. Gitleaks reported no findings in the staged release or the existing history.
- With 0.1 CPU and 512 MiB, Portfolio trained on Iris, predicted setosa and cancelled a second job in 80.83 seconds total. Peak memory measured 466,325,504 bytes. The container did not run out of memory.
- A hard task timeout forced Celery to replace its worker child. The watchdog failed the interrupted run and the next training job persisted successfully.
- Under a bounded local load all 24 requests succeeded at concurrency four. Median latency was 250 ms and p95 was 747 ms. The first 1,000-row batch passed and the next hit the weighted quota as expected.
- After deferring UMAP imports, its Linux transform test passed again. DVC confirmed the pipeline and outputs were up to date.

Corrections included installing the Playwright browser, fixing test selectors, making the approval UI responsive, adding MLflow's HTTP dependency, replacing the affected PostgreSQL 17 client with 18, removing pip from runtime images and deferring UMAP imports. The encrypted recovery helper uses a read-only, network-disabled decryptor and preserves host recovery key permissions.

## Hosted release checks

GitHub passed [application and Compose checks](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51826954680) and [security checks](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51826954775) on `0a593b6`. A Neon snapshot was taken before migration. A temporary owner session, deployment key, prediction and identical CSV and fitted artifact bytes survived the Render replacement. The test account was removed.

On the public Vercel app, a fresh guest uploaded Iris, saved a target, previewed SMOTE, trained logistic regression, inspected ROC and precision–recall curves, predicted setosa, registered and activated the model, submitted a 15-row batch and opened monitoring. The guest workspace was then erased. Desktop calibration controls, 17 mobile learning topics and keyboard interaction with PCA were also checked.

Live testing found that the JSON report writer could not serialize a timestamp. The follow-up release uses FastAPI's JSON encoder and exercises all four report downloads against a real fitted experiment. It also verifies the repository's immutable GitHub identity, removes network information from client diagnostics and rejects disabled historical models during promotion and activation. Separate test clients prevent unrelated sign-up scenarios from sharing a single address's quota. No production quota changed.

GitHub [verification](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51828329265) and [security checks](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51828329243) passed on `248a282`. The app job covered the suite, migrations, frontend checks and Playwright. Compose covered the real services, database restoration and worker recovery. All 12 security jobs passed. The guest browser workflow was repeated successfully on this final release and its temporary workspace was removed.

The live API returned revision `248a282`, the expected 3 MiB upload and 10,000 row limits, 256 MiB storage budget and training isolation. Both public origins returned the expected security headers. CORS accepted the Vercel origin and denied an unrelated origin. An extra forwarding header did not change the test workspace's socket fingerprint.

A two-account test trained a binary logistic pipeline on the public Iris set with sigmoid calibration and two selector choices. The hosted job completed in 23.2 seconds including polling. The test parsed the 12-page PDF, JSON diagnostic points, CSV metrics, HTML plots and model card. An unrelated account could not read the dataset, experiment or model card. A one-use invitation, reviewer restrictions, denied self-approval, selection of the approved 0.6 threshold and denial of a changed 0.7 threshold all passed. The active endpoint predicted setosa and accepted a 12-row batch. A scheduled drift check delivered an inbox notice that the reviewer acknowledged. Removing that reviewer invalidated the session and revoking the inference key invalidated requests. Both temporary accounts were removed.

The [initial maintenance run](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51828949689) authenticated via the immutable repository identity. Retention, due-monitor and storage checks returned successfully. Datasets and artifacts used 720,819 of 268,435,456 configured bytes. Before storage was configured, the job could succeed even when the backup step reported `not-configured`. The updated workflow now treats that outcome as a failure.

## Encrypted backup activation · December 25, 2026 UTC

The dedicated unused credential was revoked. Its replacement grants only branch storage read and write. The private bucket and both provider free plans were confirmed. Render deployed `0a00e92` with the new protected settings. Only documentation differed from the prior application revision. The health check reported an operational API and connected database.

- The [first hosted backup](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51829679602) saved a 253,599-byte age-encrypted PostgreSQL archive. The private Neon bucket independently reported the same size.
- A [second dispatch](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51829784323) found the daily archive and skipped upload. The object count, timestamp and byte count remained unchanged.
- A short-lived authenticated download was verified over HTTPS. After the local resolver refused the storage hostname, two public resolvers agreed on the addresses. The verification process used those addresses with the original hostname and TLS certificate checks. No system settings were changed.
- The downloaded archive passed age decryption and a full PostgreSQL 17 restore. A temporary network-isolated database on a memory filesystem confirmed migration `c7fc7e9ad057`, datasets and nonempty fitted model artifacts. The temporary database was discarded and production was unchanged.
- Ten simulated workflow responses covered successful, duplicate, missing, unsupported, empty, oversized and incorrectly encrypted backup results as well as a storage warning. The [updated workflow on GitHub](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51830296385) confirmed the existing archive. The active schedule runs every six hours and permits one backup per UTC date. These manual dispatches verify the backup path. Scheduled start times may vary.
- The activation pass repeated Ruff, 89 Python tests with one optional skip, frontend lint, type checking, three frontend unit tests, a production build and ten Playwright browser tests. All required checks passed locally.
- For the workflow update `0a7638c`, GitHub [application and Compose verification](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51830274672) and [security checks](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51830274834) passed. This revision changes the GitHub workflow and project status only. It requires no backend replacement.

## Historical evidence from prior revisions

The following records describe earlier source and are superseded by the current pass where status differs.

## Publication and hosted deployment · December 25, 2026

The owner approved public publication with MIT and free deployment. The public GitHub repository and initial main commit were verified. The first application workflow exposed an unsupported Ubuntu 26.04 runner for Playwright 1.58.2. After pinning the application job to Ubuntu 24.04, the [corrected verification run](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51759844899) passed both application and Compose smoke jobs. Application checks included migrations, Ruff, 58 Python tests, frontend lint, typecheck, three Vitest tests, build and eight Playwright tests. Compose exercised actual PostgreSQL, Redis, Celery, MLflow, backup restoration and worker recovery. The [security workflow](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51759844768) passed the frontend, PostgreSQL and Redis image jobs and failed the Portfolio, Full, MLflow and Python advisory jobs at retained thresholds.

Local revalidation passed 58 Python tests in 42.96 seconds, Ruff, frontend lint, TypeScript, three Vitest tests and the production build. Playwright passed all eight tests and exited 0 in 5.5 minutes. Test assertions finished before teardown stalled on Windows. Stopping only the two verified temporary test-server processes allowed cleanup to complete. This run did not refresh screenshots. The build retains the documented lazy Plotly chunk warning. Python emitted the upstream Starlette/httpx deprecation warning and a Windows physical-core discovery warning, with logical-core fallback.

The owner explicitly approved storing the ModelForge Neon connection string and password in Render's protected settings in My Workspace. Neon Free provisioning uses PostgreSQL 17 in Singapore at a fixed 0.25 CU. Creation omitted custom suspension settings after the Free account rejected an explicit timeout. The Render Free Docker service is srv-dcn5spt6e07s73euc9e0. Its initial shell-wrapper command failed with status 127, and the saved command was corrected to sh /app/start-backend.sh. Deployment dep-dcn5vo3tqb8s73c1qki0 became live with TLS PostgreSQL and the exact frontend CORS origin.

Vercel's connected tool returned 403 for project creation. The owner completed GitHub application installation and account email verification, and the signed-in dashboard deployed frontend from main to Hobby. It reported production success for dpl_7SxWUUupBp3aH8R4yyoLf6TYYczz. Read-only connected-tool lookup returned 404, so the dashboard and external HTTP/browser checks establish this deployment's evidence. No paid resource or billing change was made.

**Hosted acceptance · Exit 0.** The public [frontend](https://modelforge-ai-eight.vercel.app) and [API](https://modelforge-api-ljqd.onrender.com/api/health) passed eight recorded checks. External HTTP loaded the landing page, a deep workspace route and the production JavaScript containing the actual API address. Health reported operational, connected and demo. Swagger loaded. CORS allowed exactly the frontend origin and rejected an unrelated origin. A guest accessed four reference datasets, predicted the expected Iris species, uploaded the public Iris CSV, trained Logistic Regression, inspected held-out metrics, registered and activated its fitted version, created an expiring key and made single and batch deployment predictions. A second guest received 404 for the first guest's private dataset and experiment and could not list its model. The measured holdout accuracy was 0.93333 for this fixture and configuration.

**Hosted persistence · Exit 0.** A deliberate fresh Render deployment, dep-dcn61qmc6qcc73cc0fbg, became live on application commit e6c06ec39f1350433fe8dfe3007ae7e4ba725afc. The same guest session, registered model and inference key remained valid. Downloaded dataset and fitted artifact SHA-256 values matched before and after. Single and batch deployed prediction still worked. The temporary inference key was revoked after verification. The local private test process held tokens only in memory and wrote a credential-free proof under ignored data/.

**Hosted browser · Passed.** The public landing page launched a real guest workspace, Overview showed System operational and sample inventory, and Prediction Studio's Iris example returned setosa with probabilities. These hosted checks supplement the full local and hosted-CI browser suites. They do not establish broad hosted load capacity, proxy identity, independent accessibility conformance or provider backup automation. [Current status](PROJECT_STATUS.md)

## Follow-up engineering verification

This section records the expanded brief and supersedes the earlier dependency and image-scan conclusions below. Tests use isolated public or synthetic fixtures and separate audit Compose projects.

- **Backend suite · Exit 0.** The root command .\.venv\Scripts\python.exe -m pytest -q passed 58 tests in 44.81 seconds. The expanded suite covers all six classification/regression and Quick/Balanced/Advanced AutoML combinations, the added estimator catalog entries, atomic weighted quota contention, quality/version guidance, binary threshold metrics against scikit-learn, expired keys, password-confirmed account erasure, active-job refusal and scheduled retention. It also verifies that older dataset versions remain inspectable when a newer version introduces a different target. One upstream Starlette/httpx test-client deprecation warning remains.
- **Static checks · Exit 0.** Root Ruff and pip check passed. Frontend npm run lint, npm run typecheck, npm test and npm run build passed. Vitest passed three tests. The final entry is 332.34 kB minified and 106.50 kB gzip. Plotly remains a separate 471.36 kB gzip chunk.
- **Browser suite · Exit 0.** With MF_CHROME_PATH set to installed Chrome and MF_CAPTURE=1, npm run test:e2e passed eight tests in 1.9 minutes. All 19 pages opened on desktop and mobile. Classification and regression workflows completed. Quality report download, task confirmation, template application and guest reset were exercised. Axe checked WCAG A/AA rules on the landing page, Dataset Studio, Settings and Learning Lab. Sidebar contrast and scrollable table keyboard focus failed the initial scan and were fixed. The screenshot pass also exercised feature-selection preview and generated actual monitoring traffic. An exact-label test locator failed and was replaced with the visible combobox role. These checks supplement manual accessibility review.
- **Migration · Exit 0.** MF_DATABASE_URL pointed to isolated data/audit-results/engineering-migration.db. Alembic upgrade head and check completed with no pending operations at 0003_shared_limits. The Full PostgreSQL check also reported no new operations.
- **Categorical SHAP · Exit 0.** A script in data/full-venv trained a real categorical/numeric logistic pipeline on unique synthetic records. The explanation retained three category labels and its local contribution sum matched the actual class output within 1e-6. Categorical partial-dependence values remained valid category indices. Numeric SHAP was also exercised through the Full service API.
- **Full services · Exit 0.** The isolated modelforge-engineering stack passed compose_smoke.py against actual PostgreSQL, Redis, Celery and MLflow. It trained a numeric SMOTE job, persisted status and metrics, matched the tracked artifact byte for byte, handled invalid and cancelled jobs, and retained records and inference after restart. The SHAP-specific HTTP deadline was increased to 120 seconds to accommodate initial optional-library compilation under concurrent host load.
- **Backup restoration · Exit 0.** database_backup.py --project modelforge-engineering --compose-file docker-compose.yml --compose-file data/audit-compose.yml --verify-restore wrote a 233,175-byte private dump and restored it into a fresh database. The comparison matched five dataset records, six experiments, 30,151 stored artifact bytes and migration revision 0003_shared_limits. The recovery database and dump are preserved locally for inspection.
- **Bounded local load · Exit 0.** bounded_load.py --api http://127.0.0.1:18000 ran 24 successful single predictions at concurrency four in 1.486 seconds. Median HTTP latency was 234.78 ms and sampled p95 was 299.09 ms. Two 500-row batches succeeded. A further 1,000-row reservation received 429 at the configured shared row quota. These results characterize this local sample and provide no hosted capacity guarantee.
- **Secrets · Exit 0 for baseline history.** Gitleaks 8.30.1 scanned all four baseline commits and reported no leaks. Its executable and Trivy 0.77.0 were checked against official release SHA-256 files. Staged and final-history scan results follow in the publication review.
- **npm advisories · Exit 0.** The final lock, including @axe-core/playwright 4.14.1, reported zero known findings.
- **Python advisories · Exit 1 for each lock.** Base, development and Full pip-audit scans reported one unresolved Pillow 13.0.0 advisory, CVE-2026-137940. PyPI listed 13.0.0 as the latest release and no fixed version was reported. No advisory was suppressed.
- **Container scans.** Initial NGINX/Alpine findings were addressed with the current stable Alpine 3.24 image and OS upgrades. Full six-image scanning led to patched PostgreSQL, Redis and MLflow builds. PostgreSQL privilege dropping now uses Alpine's su-exec in the existing entrypoint scripts. MLflow packaging updates include setuptools 84.2.1, jaraco.context 6.1.0 and wheel 0.46.2. The final frontend, PostgreSQL and Redis scans returned exit 0 with no high/critical findings. The Full backend and worker each retain 53 Debian findings plus one optional LightGBM finding. The MLflow image retains 53 Debian findings. These remaining entries report no fixed version for the selected package/distribution, and their scans return exit 1. No advisory was suppressed. An initial parallel scan hit a shared cache lock and was rerun serially.

**Final service-image integration · Exit 0.** A fresh modelforge-releasecheck project built all six updated images. Alembic check, real worker execution, numeric SHAP, MLflow HTTP tracking and byte-identical artifact comparison, job failure/cancellation and full-service restart persistence passed again after the supporting-image updates. PostgreSQL's final entrypoint rebuild started against the preserved volume, retained seven experiment records and passed the application schema check. MLflow pip check reported no broken requirements.

**Worker hard-timeout recovery · Exit 0.** The final command was python infrastructure/verify_worker_recovery.py --project modelforge-engineering --compose-file docker-compose.yml --compose-file data/audit-compose.yml. It temporarily stopped the normal worker, launched an isolated one-second global-limit worker, observed hard-limit/SIGKILL logs and a changed child PID, exercised stale-job reconciliation by advancing the record age, removed that test worker, restored normal limits and verified a persisted subsequent experiment. Both worker_child_replaced and subsequent_training_persisted were true. Earlier per-task override and same-short-budget retry probes failed and prompted this stronger control.

**Portfolio · Exit 0.** The final compose_smoke.py --portfolio command against modelforge-engineering-portfolio completed with a real PostgreSQL database, in-process training and no broker. Numeric SMOTE training, saved metrics and model bytes, prediction and persistence after API restart passed. The 0.10 CPU and 512 MiB caps were retained. Peak memory was 176,852,992 bytes, about 169 MiB. The initial five-second health probe timed out and the initial 90-second restart wait expired during cold startup on the shared host. The probe now allows 15 seconds with a startup grace period and the Portfolio acceptance poll allows a bounded 240 seconds. Final probes succeeded.

The guest-reset browser test now resumes a fresh session, verifies a new token and uses its overview and dataset library. Logout clears cached authentication as well as workspace queries. Its first expanded assertion expected an automatic navigation to Overview. The application preserves the current Settings route, so the test now follows the actual navigation control. The final browser run passed eight tests in 1.7 minutes.

The publication and deployment section above records the initial hosted Actions, public application and restart-persistence results. The later encrypted backup activation section supersedes these historical checks.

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
