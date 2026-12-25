# ModelForge AI final engineering report

## Delivered improvements

The existing application was extended in place. Dataset quality, comparison, guidance and reports now connect to the actual stored versions. AutoML exposes candidate time, fold scores, generalization gaps and transformed input counts. Binary threshold analysis uses saved held-out outputs. Categorical SHAP perturbs original inputs through the actual fitted pipeline.

The final compatibility check also covers older dataset versions after the latest version changes its target column. The local review server uses a fresh demo database under ignored data/ so the original local database is preserved.

Shared database counters replace process-local quotas. New inference keys expire. Settings supports confirmed account deletion or guest reset. Active jobs prevent erasure. Retention runs bounded batches while the service is awake. Upload and artifact storage reservations have database-backed limits.

Supporting PostgreSQL, Redis and MLflow images have explicit patch layers. Six-image scans are clean at high/critical severity for the frontend, database and broker. Remaining Debian and optional model-library findings retain their failure gates. The final Full stack repeated its real tracking, worker and restart checks after these updates.

The guided demo uses real public datasets and actual training. Deployment Center provides inference copying and scoped lifecycle history. Accessibility checks led to contrast and keyboard fixes. Seventeen screenshots were captured through Playwright.

Architecture, API, contribution, security and changelog documents, GitHub issue and pull request templates, security CI, deployment hooks and backup verification are prepared. [Architecture](ARCHITECTURE.md) · [API documentation](API_DOCUMENTATION.md) · [Completion audit](FINAL_COMPLETION_AUDIT.md)

## Algorithm support

- Classification supports Logistic Regression, KNN, Decision Tree, Random Forest, Extra Trees, SVM, Gaussian Naive Bayes, AdaBoost, Gradient Boosting and Histogram Gradient Boosting. Optional XGBoost and LightGBM require Full dependencies.
- Regression supports Linear and Polynomial Regression, Ridge, Lasso, Elastic Net, Decision Tree, Random Forest, Extra Trees, SVR, KNN and Gradient Boosting, with optional XGBoost and LightGBM.
- Unsupervised support includes K-means, DBSCAN, agglomerative clustering, Gaussian mixtures, Isolation Forest, LOF, One-Class SVM, PCA and t-SNE. Prediction is disabled for transductive methods.

## Evidence and assessments

- **College AI/ML project · Ready for demonstration.** The base estimator catalog, split safety, evaluation, full user workflows and real UI captures have executable evidence.
- **GitHub portfolio · Published with MIT.** Documentation, source, tests and publication review are public at the approved GitHub destination.
- **Public demo · Deployment in progress.** A Neon Free project exists. Render credential-transfer approval and Vercel GitHub application access remain blockers, followed by HTTPS configuration and hosted acceptance.
- **Engineering quality · Locally verified with operational gaps.** Fifty-eight backend tests, three frontend unit tests and eight browser tests passed. Lint, types, build and migrations passed. Every action/input combination is not exhaustively covered.
- **ML correctness · Verified for exercised contracts.** Training-fold preprocessing and SMOTE, held-out metrics, serialization, mode comparisons and selected explanation properties have tests. Grouped/temporal evaluation, calibration and cross-environment reproducibility remain domain and test work.
- **MLOps maturity · Demonstrated locally, partial operational coverage.** Real PostgreSQL, Redis, Celery, tracking, artifact and restart checks passed. Backup restoration and bounded inference load ran. A dedicated worker's global hard limit killed its child, replacement was observed, the stale record failed and a subsequent job completed under the restored normal budget. Independent approvals and notification operations remain pending.
- **Security readiness · Partial.** Authenticated ownership, shared quotas, lifecycle checks, parsing controls, headers and safe error paths have evidence. Scanner findings and hosted proxy/capacity controls prevent a general production-security claim.
- **Full production · Incomplete.** Resolve the release gates and operational items in the completion audit before a production assurance claim.

The complete commands, exit codes, observed failures and results are in [TEST_REPORT.md](TEST_REPORT.md). Vulnerability scope and mitigation are in [SECURITY_REVIEW.md](SECURITY_REVIEW.md).

## Publication, deployment and costs

The owner approved publication of [Aditya-garg02/ModelForge-AI](https://github.com/Aditya-garg02/ModelForge-AI) with MIT, and the repository is public. Its initial main commit and visibility were verified. The first hosted Compose smoke job passed. Browser installation failed on the newest Ubuntu runner, so the application job is pinned to Ubuntu 24.04 for revalidation. Security thresholds remain active and reported failures.

The modelforge-ai PostgreSQL 17 project is provisioned in Singapore in the existing Neon Free organization, fixed at 0.25 CU. The owner selected Render's My Workspace. Automatic approval review blocked creating its Free backend because that action transfers the live database credential to Render. Explicit approval for the credential destination is required. Vercel's Hobby team is connected, but project creation returned HTTP 403. No signed-in CLI fallback exists, and the signed-in web import page requires GitHub application installation. No frontend or hosted API URL has been verified. [Current status](PROJECT_STATUS.md)

The Portfolio proposal uses Vercel Hobby, Render Free and Neon Free within their current quotas. Continuous workers, dedicated scheduling, larger databases, private tracking and optional object storage can incur costs and require separate approval. The Render deployment skill was used to verify current provider constraints. [Deployment instructions and rollback](DEPLOYMENT_GUIDE.md)

The owner reviewed and approved public publication and MIT. Paid resources and billing changes remain outside this authorization. [Publication review](PUBLICATION_REVIEW.md)
