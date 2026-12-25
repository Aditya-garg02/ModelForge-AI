# ModelForge AI project status

Updated in the follow-up engineering pass. The project includes the working local application, advanced dataset and ML controls, shared security state and cloud configuration. The final completion audit records the current verification and publication gates.

## Publication and deployment update · December 25, 2026

- Published [Aditya-garg02/ModelForge-AI](https://github.com/Aditya-garg02/ModelForge-AI) publicly on main after the owner's explicit approval. The existing MIT license is confirmed and retained.
- Created the modelforge-ai PostgreSQL 17 project in Singapore in the connected Neon Free organization. Compute is fixed at 0.25 CU with the Free plan's default idle suspension. No paid plan or billing change was made.
- The owner selected Render's My Workspace. Automatic approval review rejected creation of the Free backend because its payload sends the live Neon database credential to Render. Explicit approval for storing that credential in Render's MF_DATABASE_URL environment variable is required. No ModelForge Render service was created by that attempt.
- Vercel's connected team is aditya-garg02 on Hobby. Project creation returned HTTP 403 with the message that the connection lacks permission to create the project. No signed-in Vercel CLI fallback exists. The signed-in import page separately requires installation of the GitHub application for the source account. No Vercel project or deployment was created.
- The first hosted application run passed checks through the frontend build and passed the Compose smoke job. Browser installation failed because ubuntu-latest resolved to Ubuntu 26.04, which Playwright 1.58.2 does not support. The application job is now pinned to Ubuntu 24.04. Hosted verification of this correction follows the push.
- Hosted security jobs retained their failure thresholds. Frontend, PostgreSQL and Redis image jobs passed. Portfolio, Full, MLflow and the Python advisory job failed. The existing advisory review remains applicable. The public demo has no verified URL, and hosted browser and restart-persistence acceptance remain pending.

## Core workflow

ModelForge AI lets students and developers move from a dataset to a versioned prediction API in a single workspace. Guests can try four attributed public datasets and fitted reference models. Users can upload CSV, XLSX, or JSON, profile the data, set preprocessing and feature recipes, train and compare estimators, explain predictions, register a fitted version, and run single or batch inference. The platform also provides unsupervised analysis, monitoring and reports, and an interactive Learning Lab.

## What changed in this audit

- Added descriptive data-quality scores and JSON reports, target-leakage and imbalance guidance, dataset-version comparison and preprocessing templates. Suggested tasks require user confirmation.
- Expanded the catalog with Extra Trees for classification and regression, classification Histogram Gradient Boosting and regression KNN. AutoML now records candidate duration, fold scores, generalization gaps and transformed feature count.
- Added binary threshold diagnostics for saved held-out predictions and bounded categorical SHAP using original inputs through the fitted pipeline. Inference explains the calibration limit.
- Replaced process-local rate counters with atomic database counters. New API keys expire. Settings supports account erasure and guest reset with confirmation and active-job checks. Scheduled retention runs bounded batches while the API is active. Stored model artifacts have a workspace quota.
- Added a guided demo, deployment/model history, copyable inference examples and automated accessibility tests. Sidebar contrast and table keyboard focus were corrected after actual Axe findings.
- Added architecture, API, contribution, security and changelog documents, GitHub templates, dependency/history/image security workflows, an approval-environment deployment workflow, and PostgreSQL backup and restoration verification.

### Prior audit additions

- Multiclass classification now reports one-vs-rest ROC and precision–recall curves, ROC AUC, and average precision on held-out rows. Optional SMOTE runs inside each training fold for numeric classification. Regression handles undefined R², and the LOF display uses fitted outlier scores.
- Upload parsing and XLSX storage bounds, CSV exports, API input errors, rate limits, queue admission and guest API key expiry were hardened. The retention command previews scoped deletions by default. Runtime and development lockfiles were patched and rescanned.
- Images pretrain public reference models at build time. The CPU-only Portfolio profile serves them without Redis, a separate worker, or MLflow. The Full profile adds Redis-backed Celery and MLflow, both exercised against real services. The landing page now loads 106.24 kB of entry JavaScript after gzip, down from 146.73 kB, with graphs loaded on demand.
- The README includes 13 screenshots captured by Playwright and three architecture diagrams. Deployment instructions describe GitHub, Vercel, Render and Neon setup and the hosted acceptance checks.

## Current verification

The expanded backend suite passed 58 tests, including all six supervised task/AutoML-mode combinations, atomic quota contention, scheduled retention and account erasure. Eight browser tests passed, including quality download, guest reset and automated accessibility checks on the landing page, Dataset Studio, Settings and Learning Lab. Final infrastructure and advisory evidence is recorded in [test report](TEST_REPORT.md).

Current security scans supersede the earlier clean dependency report. Pillow 13.0.0 and optional LightGBM 4.6.0 retain reported advisories. Their affected image-math and external-model parsing paths are outside this API. Available container OS and packaging updates are included. Frontend, PostgreSQL and Redis have no high/critical image findings. API, worker and tracking images retain documented Debian/package findings with no fixed versions reported for the selected distribution. [Security review](SECURITY_REVIEW.md)

### Previous milestone evidence

- 43 Pytest tests, three Vitest tests, and six Playwright tests passed. Ruff, ESLint, TypeScript and the production build passed. Playwright opened all 19 workspace pages at desktop and mobile widths and completed classification and regression workflows through registration and prediction.
- Both Docker profiles built and started. PostgreSQL migrations and service health passed. The Portfolio instance trained and served under a 0.10 CPU, 512 MiB limit. The Full stack completed a Redis-backed training job, checked failure and queued cancellation, verified numeric SHAP additivity, and confirmed the PostgreSQL records and byte-identical MLflow model artifact survived service restarts.
- The base, development and Full Python locks and the npm lock reported zero known advisories in the final scans. The test report documents dependency, build and container-image scan scope. [Test report](TEST_REPORT.md)

## Readiness verdicts

1. **College AI/ML project · Ready.** The working application, real model outputs, evaluation checks, learning content and reproducible local instructions support a classroom demonstration and assessment.
2. **GitHub portfolio · Published with MIT.** The source, tests, screenshots, setup and audit documents are public. The first hosted checks and runner correction are recorded above.
3. **Public demo · Deployment in progress with access blockers.** Both local profiles passed and the Neon Free project exists. Render credential-transfer approval and Vercel GitHub application access remain pending, followed by hosted browser and persistence acceptance. No live demo URL has been verified. [Deployment guide](DEPLOYMENT_GUIDE.md)
4. **Full production · Incomplete.** Hosted acceptance, upstream advisory resolution, independent approval roles, notification delivery, comprehensive load and recovery evidence, external storage at scale and operational response remain gates. [Security review](SECURITY_REVIEW.md)

See the [requirements audit](REQUIREMENTS_AUDIT.md) for the original specification coverage and prioritized remaining work.

The [final completion audit](FINAL_COMPLETION_AUDIT.md) tracks the expanded brief. GitHub publication and MIT confirmation are complete. Cloud deployment status is recorded above.
