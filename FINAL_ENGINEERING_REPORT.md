# ModelForge AI engineering report

[Open the app](https://modelforge-ai-eight.vercel.app) · [API documentation](https://modelforge-api-ljqd.onrender.com/api/docs) · [Public MIT repository](https://github.com/Aditya-garg02/ModelForge-AI) · [Release evidence](TEST_REPORT.md)

The backend runs [0a00e92](https://github.com/Aditya-garg02/ModelForge-AI/commit/0a00e9283e22f3b89345420e8f32120b8e7510bd), which has the same application code as the tested release 248a282. The guest browser test and two-account approval workflow passed on the public deployment. [Automated verification](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51828329265) and [hosted maintenance](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51829679602) passed. Automatic encrypted backups are active. A recovery drill restored the first cloud archive into a temporary PostgreSQL 17 database.

## What the platform does

A student or practitioner can explore a reference experiment or upload a private CSV, XLSX or JSON table, inspect quality and leakage risks, prepare features, compare pipelines, evaluate held-out results and serve a registered version. Workspaces keep data, experiments, keys, predictions, approvals and alerts together. Seventeen learning topics and five interactive demonstrations explain the mathematics behind the models.

## Release changes

- Owners invite editors and reviewers with one-use codes. A workspace can require a second person to approve the exact model version and binary threshold. Revocation invalidates the collaborator's workspace sessions and keys.
- Training compares feature selectors on shared splits, supports voting ensembles and can calibrate classification probabilities on a separate partition. Evaluation includes bootstrap intervals, classification and regression diagnostics, reliability bins and permutation importance.
- Model cards record configuration, schema and metrics. Reports provide PDF and HTML with plots, JSON with chart data, and CSV metrics. The inference playground executes a real request against an active version.
- Scheduled checks deliver drift, latency and error alerts to a workspace inbox with history, duplicate suppression and acknowledgement. Guest retention, aggregate storage limits, prediction history caps and hard training deadlines protect the bounded deployment.
- The public Iris example runs through a DVC pipeline with a recorded lock. Plain and age-encrypted PostgreSQL recovery were exercised in fresh local databases.

## Architecture and cost

The React 19, TypeScript and Vite interface runs on Vercel Hobby. The FastAPI service runs Python 3.12 in a non-root container on Render Free. SQLAlchemy and Alembic manage Neon Free PostgreSQL 17. Uploaded tables and fitted artifacts stay in the database across backend replacements. The free profile runs one isolated training process at a time. It accepts up to 3 MiB, 10,000 rows and 50 columns per upload, with a shared 256 MiB budget for datasets and model artifacts.

The local Full profile adds Redis, Celery, MLflow, SHAP, XGBoost and UMAP. Public hosting remains on the existing free plans. No paid worker, database upgrade or billing change was made. The [architecture](ARCHITECTURE.md) and [deployment guide](DEPLOYMENT_GUIDE.md) describe the profiles and recovery procedure.

## Algorithm catalog

| Task | Available methods |
| --- | --- |
| Classification | Logistic regression, K-nearest neighbors, decision tree, random forest, Extra Trees, SVM, Gaussian naive Bayes, AdaBoost, gradient boosting, histogram gradient boosting, soft voting and optional XGBoost |
| Regression | Linear and polynomial regression, Ridge, Lasso, Elastic Net, decision tree, random forest, Extra Trees, SVR, K-nearest neighbors, gradient boosting, averaging ensemble and optional XGBoost |
| Clustering | K-means, DBSCAN, agglomerative clustering and Gaussian mixtures |
| Anomaly detection | Isolation Forest, Local Outlier Factor and one-class SVM |
| Dimensionality reduction | PCA, t-SNE and optional UMAP |

Grid, random and Optuna search use bounded candidate sets. The engine fits transformations and the estimator as one pipeline within each fold. Selection uses validation scores. The final supervised model is evaluated on a separate test partition. Transductive methods have no out-of-sample deployment. The [runtime catalog](https://modelforge-api-ljqd.onrender.com/api/algorithms) is authoritative for the public profile.

## Verification and security

The base suite passed 89 Python tests with one optional UMAP test skipped. The Full ML suite passed 60 tests, including UMAP, with a separate successful UMAP rerun after startup optimization. Ruff, frontend lint, type checking, three frontend tests, production build and ten Playwright tests passed. PostgreSQL and SQLite migrations passed drift checks. The local worker recovery test interrupted an actual job, observed child replacement and verified a later job completed. [Detailed test record](TEST_REPORT.md)

The images no longer ship ReportLab, Pillow or LightGBM. LightGBM records remain visible while serving and promotion are disabled. A vector PDF writer replaces image-dependent rendering. The application enforces workspace access at the API, ignores untrusted forwarding headers, hashes credentials and refuses uploaded serialized models. Four Python locks, the npm lock, repository history and six runtime images passed the [GitHub security checks](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51828329243). The [security review](SECURITY_REVIEW.md) covers scope and limitations.

## Readiness by use case

| Area | Assessment | Evidence or limitation |
| --- | --- | --- |
| College AI/ML project | Ready for demonstration | Train, evaluate, explain and serve actual models. Learning exercises and the reproducible Iris example support a viva. |
| GitHub portfolio | Ready to share | Public MIT source, screenshots, automated checks, architecture and test evidence. |
| Public demo | Ready for small workloads | Hosted training, inference, migration and browser checks. Cold starts and shared limits can delay requests. |
| Engineering quality | Strong automated coverage | API, UI, migrations, container integration and worker recovery exercised. Formal human accessibility testing remains open. |
| ML correctness | Verified for tested tasks | Split isolation, fitted preprocessing, separate calibration, evaluation and serialization have tests. Grouped and temporal datasets need suitable study designs. |
| MLOps maturity | Demonstrated end to end | Versioning, independent approval, key-based serving, alerting and recovery work within the tested profiles. Heavy services run locally. |
| Security readiness | Suitable for the bounded demo | Current release checks and tenant tests passed. Monitoring and dependency review need continued ownership. |
| Full production | Further work required | Repeat recovery drills, validate sustained capacity, assign incident and privacy responsibilities and establish availability objectives. |

The new storage credential is limited to the application branch and needs rotation before expiry. Keep a separate secure copy of the private recovery key. The public demo is intended for non-sensitive examples. See [project status](PROJECT_STATUS.md) for the latest hosted revision, evidence and remaining decisions.
