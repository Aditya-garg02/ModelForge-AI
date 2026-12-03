# ModelForge AI project status

Updated December 3, 2026. The audited milestone includes the working local application, two verified Docker profiles, and configuration for a hosted portfolio demo.

## Core workflow

ModelForge AI lets students and developers move from a dataset to a versioned prediction API in a single workspace. Guests can try four attributed public datasets and fitted reference models. Users can upload CSV, XLSX, or JSON, profile the data, set preprocessing and feature recipes, train and compare estimators, explain predictions, register a fitted version, and run single or batch inference. The platform also provides unsupervised analysis, monitoring and reports, and an interactive Learning Lab.

## What changed in this audit

- Multiclass classification now reports one-vs-rest ROC and precision–recall curves, ROC AUC, and average precision on held-out rows. Optional SMOTE runs inside each training fold for numeric classification. Regression handles undefined R², and the LOF display uses fitted outlier scores.
- Upload parsing and XLSX storage bounds, CSV exports, API input errors, rate limits, queue admission and guest API key expiry were hardened. The retention command previews scoped deletions by default. Runtime and development lockfiles were patched and rescanned.
- Images pretrain public reference models at build time. The CPU-only Portfolio profile serves them without Redis, a separate worker, or MLflow. The Full profile adds Redis-backed Celery and MLflow, both exercised against real services. The landing page now loads 106.24 kB of entry JavaScript after gzip, down from 146.73 kB, with graphs loaded on demand.
- The README includes 13 screenshots captured by Playwright and three architecture diagrams. Deployment instructions describe GitHub, Vercel, Render and Neon setup and the hosted acceptance checks.

## Verification

- 43 Pytest tests, three Vitest tests, and six Playwright tests passed. Ruff, ESLint, TypeScript and the production build passed. Playwright opened all 19 workspace pages at desktop and mobile widths and completed classification and regression workflows through registration and prediction.
- Both Docker profiles built and started. PostgreSQL migrations and service health passed. The Portfolio instance trained and served under a 0.10 CPU, 512 MiB limit. The Full stack completed a Redis-backed training job, checked failure and queued cancellation, verified numeric SHAP additivity, and confirmed the PostgreSQL records and byte-identical MLflow model artifact survived service restarts.
- The base, development and Full Python locks and the npm lock reported zero known advisories in the final scans. The test report documents dependency, build and container-image scan scope. [Test report](TEST_REPORT.md)

## Readiness verdicts

1. **College AI/ML project · Ready.** The working application, real model outputs, evaluation checks, learning content and reproducible local instructions support a classroom demonstration and assessment.
2. **GitHub portfolio · Ready for publication approval.** The source, tests, screenshots, setup and audit documents are in local Git history. The first hosted Actions run follows publication.
3. **Public demo · Ready for hosted acceptance after approval.** Both local deployment profiles passed. GitHub publication, provider account setup, secret entry, and the browser workflow and persistence check on the hosted service are pending. No live demo URL has been verified. [Deployment guide](DEPLOYMENT_GUIDE.md)
4. **Full production · Incomplete.** Shared rate limits, capacity and recovery tests, automatic retention and account deletion, backups, service monitoring, and image/provenance scanning remain operational gates. [Security review](SECURITY_REVIEW.md)

See the [requirements audit](REQUIREMENTS_AUDIT.md) for the original specification coverage and prioritized remaining work.
