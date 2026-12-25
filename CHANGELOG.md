# Changelog

## Current engineering pass

- Added descriptive dataset-quality reports, task guidance, leakage warnings and version comparison.
- Expanded estimator support with classification and regression Extra Trees, classification Histogram Gradient Boosting and regression KNN.
- Added AutoML fold scores, candidate time, generalization gap and transformed feature count.
- Added shared database request quotas, explicit key expiration, transactional account erasure and scheduled retention.
- Added saved binary threshold diagnostics and original-input categorical SHAP perturbation.
- Added API, architecture, contribution and security documents, GitHub templates and backup verification tooling.
- Added patched PostgreSQL, Redis and MLflow image builds and expanded security CI to scan all service images.

Verification outcomes and remaining work are tracked in FINAL_COMPLETION_AUDIT.md and TEST_REPORT.md.

## Prior audited milestone

Commits 3a9ce37 and 76c9ae0 added training-fold SMOTE, multiclass ROC and precision–recall, upload hardening, dependency patches, Docker verification and genuine UI captures.
