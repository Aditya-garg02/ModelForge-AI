# ModelForge AI project status

Updated December 2, 2026. Current milestone is the locally verified portfolio application, with cloud configuration prepared for deployment.

## Completed

- **Phase 1 · Foundation.** Modular monorepo, Alembic migrations, responsive dark and light workspace, landing page, 19 workspace routes, and four attributed reference datasets.
- **Phase 2 · Core ML.** Validated CSV, XLSX, and JSON ingestion, version management, profiling, statistics, Plotly box and violin plots, correlation and missingness, and fitted preprocessing and feature recipes.
- **Phase 3 · AutoML and evaluation.** Manual and automated supervised training, real progress and retries, three tuning engines, validation leaderboards, held-out metrics, bounded learning curves, fitted artifact exports, and batch and single predictions.
- **Phase 4 · Advanced ML.** Clustering, anomaly detection, PCA, t-SNE, global permutation importance, local feature sensitivity, and optional bounded SHAP and boosted estimators. The Learning Lab includes five interactive visualizations and separate NumPy implementations.
- **Phase 5 · MLOps.** Database-backed experiments and reproducible configs, model versioning and alias promotion, active inference routes, hashed API keys, monitoring, saved monitoring snapshots, and optional worker and MLflow components.
- **Phase 6 · Product experience.** Accounts and per-session guest workspaces, backend-driven overview, settings, educational documentation, viva preparation, and PDF, HTML, CSV, and JSON reports.
- **Phase 7 · Delivery infrastructure.** Dependency locks, CI, SQLite and PostgreSQL configuration, two Compose profiles, deployment instructions, and resource and ownership checks.
- **Phase 8 · Portfolio assets.** Genuine screenshots captured from the running app and a repository-ready README. Public deployment remains pending.

## Verification

- Python 3.12: 17 Pytest tests passed. They cover upload formats, split leakage, tuning, unsupervised estimators, auth, tenant isolation, artifact serialization, deployment access, monitoring, and reports.
- Frontend: Three Vitest tests and three Playwright tests passed. ESLint, the TypeScript check, and the production Vite build passed. The browser checks cover training and inference from an uploaded dataset, mobile navigation and layout, and Plotly rendering.
- Alembic upgraded SQLite, found no pending schema operations, and generated PostgreSQL SQL successfully. Both Compose profiles passed configuration validation.
- The optional environment installed from its lockfile. XGBoost and LightGBM were exercised for classification and regression. A SHAP smoke test verified the base value and feature contributions summed to the prediction. A Celery eager task completed a job, and MLflow recorded an experiment in a disposable tracking database.
- Docker Compose services could not be started on this machine because the Docker engine was unavailable. PostgreSQL service and the Redis transport still need live verification. LightGBM emitted upstream scikit-learn feature-name warnings on the transformed NumPy matrix. The lazy Plotly bundle triggered Vite’s size warning.

## Architecture decisions

- The train and validation splits determine selection. The held-out test split measures the selected refit, while scikit-learn fits preprocessing independently inside cross-validation folds.
- Model artifacts and dataset versions use capped database blobs, including on the portfolio profile. This provides persistence across Render filesystem resets and keeps local and cloud storage behavior consistent.
- Local training deliberately uses one worker with cooperative cancellation and stage-level budgets. The full Compose worker adds process time limits. Training is CPU-only.
- Reference examples are read-only. A guest or signed-in account gets a separate workspace for uploads, jobs, predictions, and deployments. Guest tokens expire after 24 hours.

## Pending and known limits

- Publish and verify the Vercel, Render, and Neon deployment after the repository and accounts are connected. No live URL has been verified. Follow [deployment instructions](docs/DEPLOYMENT.md).
- Run both Compose profiles on a host with Docker Engine, exercise PostgreSQL against migrations, run a job through the Redis broker, and verify the networked MLflow service.
- Before broader public use, add retention and cleanup for expired guests and telemetry, external artifact storage for high-volume workloads, distributed rate limiting, and storage monitoring.
- Remaining ML extensions include SMOTE, optional UMAP and DVC, multiclass PR and ROC curves, richer SHAP support for categorical models, scheduled alert delivery, and feature selection comparison across automatically paired runs. Retraining, promotion, and deployment are explicit workspace actions.
