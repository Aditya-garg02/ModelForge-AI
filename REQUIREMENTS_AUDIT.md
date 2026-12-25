# ModelForge AI requirements audit

This current assessment supersedes earlier pending lists. Detailed execution evidence is in TEST_REPORT.md and current hosted status is in PROJECT_STATUS.md.

| Requirement group | Implemented scope |
| --- | --- |
| 1–3 · Architecture, catalog and sample data | React/TypeScript/Vite frontend, FastAPI/SQLAlchemy API, PostgreSQL, fitted sklearn pipelines, attributed public datasets and build-time reference models |
| 4–9 · Dataset workbench | CSV/XLSX/JSON bounds, profiling, interactive exploration, quality score, target/leakage guidance, versions/comparison, preprocessing templates and fitted feature engineering |
| 10–13 · Training/AutoML | Supervised/unsupervised catalog, cross-validation, held-out selection, bounded grid/random/Optuna, candidate timing/folds/gaps, voting and selector comparisons; optional UMAP in Full |
| 14–16 · Evaluation/explanation | Classification/regression/clustering diagnostics, held-out bootstrap intervals, separate-partition sigmoid calibration, threshold diagnostics, permutation importance and bounded numeric/categorical SHAP |
| 17–20 · MLOps/inference | Tracking/registry/history, model cards, version/threshold approvals, actor roles, API keys, single/batch prediction, real API playground, drift/serving alerts and monitoring exports |
| 21 · Learning Lab | Seventeen topics with equations/cost/worked examples and viva questions, NumPy examples, five deterministic interactive demos |
| 22 · Accounts/workspaces | Registration/login/logout, guest isolation, expiring sessions, rename/erasure, invitations, multiple accessible workspaces, member revocation and independent reviewer role |
| 23 · Reports | Parse-tested PDF, escaped HTML, metrics CSV and full JSON; real diagnostic plots and optional Full SHAP sections |
| 24–27 · Storage/security/testing/local infrastructure | Migrations, authenticated ownership, atomic quotas, process isolation, non-root patched containers, scanner gates, lifecycle/retention, plain/encrypted recovery and reproducible DVC example |
| 28–31 · Delivery/repository/status | Public GitHub with MIT, free Vercel/Render/Neon deployment, CI, architecture/API/contribution documents, real screenshots and current status ledger |

## Bounded profiles

Portfolio is the free public app. Full is the optional local Compose profile with Redis/Celery, MLflow, SHAP and UMAP. LightGBM is intentionally disabled due to an unpatched upstream advisory. XGBoost and other supported ensembles remain available in Full.

Database-backed datasets and fitted artifacts remain durable and access controlled with a 256-MiB aggregate application budget. The private Neon object bucket holds encrypted daily backups. A full recovery test passed using a downloaded archive. Moving large live artifacts out of PostgreSQL is unnecessary within the current bounded free quota and is an operator migration when usage warrants it.

## Remaining decisions and operational limits

- Rotate the storage credential before expiry, safeguard the recovery identity and periodically test a fresh archive. The database and private bucket share a provider account.
- Free cold starts, capacity and best-effort schedule timing remain. No paid background services were provisioned.
- Formal screen-reader/user assessment, representative long-duration hosted load/soak tests and an organizational response/privacy owner remain ongoing operational responsibilities.
- Future upstream vulnerabilities require new scans and updates. A fixed LightGBM release is needed before re-enabling it.

No completeness or production-security claim is inferred from passing a bounded automated suite.
