# Changelog

## Automatic encrypted backups

- Rotated the unused storage credential and activated daily encrypted database backups in the existing free deployment.
- Restored the first cloud archive into an isolated PostgreSQL 17 instance and confirmed a repeat run avoided a duplicate.
- Made a missing daily backup fail the maintenance workflow even when storage and retention checks succeed.

## Security and completion update

- Removed affected PDF/image dependencies and disabled unpatched LightGBM; patched/minimized runtime images and retained severity gates.
- Added independent reviewer approvals, actor-scoped collaboration, calibrated serving thresholds, ensembles, selector comparisons and confidence intervals.
- Added scheduled in-app drift/health alerts, API playground, model cards and richer exports.
- Added hard Portfolio process limits, proxy trust controls, aggregate quotas, OIDC maintenance, encrypted backup/recovery support and a private free bucket.
- Added optional UMAP, seventeen worked learning topics and an executed DVC example.
- Fixed timestamps in JSON report downloads, matched GitHub's immutable workflow subject, removed proxy-network details from identity diagnostics and closed direct activation of disabled historical models.

## Earlier engineering pass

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
