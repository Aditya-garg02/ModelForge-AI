# ModelForge AI

**From Raw Data to Production Intelligence.**

[Open the live app](https://modelforge-ai-eight.vercel.app) · [API reference](https://modelforge-api-ljqd.onrender.com/api/docs) · [Engineering report](FINAL_ENGINEERING_REPORT.md) · [Public source](https://github.com/Aditya-garg02/ModelForge-AI) · MIT licensed.

The Portfolio demo runs on Vercel Hobby, Render Free and Neon Free. Hosted classification, inference, tenant isolation and restart persistence passed on December 25, 2026. Free services can take longer to wake after inactivity. See [verification and limitations](PROJECT_STATUS.md).

![React](https://img.shields.io/badge/React-19-20232a?logo=react)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.8-f89939?logo=scikitlearn)
![License](https://img.shields.io/badge/license-MIT-8b6de8)

ModelForge AI is an end-to-end ML workspace for a B.Tech AI/ML project and portfolio. Upload a dataset, explore and prepare it, train candidates, inspect held-out results, register a fitted pipeline, and run inference. Guest workspaces include four reference datasets and ready-to-use fitted models. Container images train those reference models at build time. The manual setup seeds them on its first server startup. Each guest session has its own writable workspace.

![ModelForge AI workspace showing actual sample experiments](docs/screenshots/workspace.png)

![Model evaluation built from a browser-trained Iris experiment](docs/screenshots/evaluation.png)

[Landing](docs/screenshots/landing.png) · [Dataset Studio](docs/screenshots/dataset-studio.png) ·
[Data Explorer](docs/screenshots/data-explorer.png) · [Preprocessing](docs/screenshots/preprocessing-studio.png) ·
[AutoML](docs/screenshots/automl-studio.png) · [Explainable AI](docs/screenshots/explainable-ai.png) ·
[Experiment Tracker](docs/screenshots/experiment-tracker.png) · [Registry](docs/screenshots/model-registry.png) ·
[Prediction](docs/screenshots/prediction-studio.png) · [Learning Lab](docs/screenshots/learning-lab.png) ·
[Mobile Learning Lab](docs/screenshots/learning-mobile.png)

## What you can do

- Upload CSV, XLSX, or row-oriented JSON. Compare dataset versions and inspect profile statistics, target balance, and feature correlations.
- Train classification, regression, clustering, anomaly detection, and dimensionality reduction estimators. Preview preprocessing recipes, run AutoML, or search bounded estimator parameters using grid, random, or Optuna searches.
- Inspect holdout scores, confusion matrices, binary and multiclass one-vs-rest ROC and precision–recall curves, residuals, and feature importance. Optional SMOTE resamples numeric classification inputs within each training fold. Export experiments as PDF, HTML, CSV, and JSON.
- Reproduce a run, version its artifact, assign champion or challenger aliases, and activate an API-key-protected deployment on the application backend.
- Run single and batch inference. Record observed labels, view drift statistics, and explicitly register and promote a retrained candidate.
- Work through interactive ML demonstrations and viva questions. The beginner-friendly NumPy implementations live in [education.py](ml_engine/education.py).

See the [requirements audit](REQUIREMENTS_AUDIT.md), [test report](TEST_REPORT.md), and [project status](PROJECT_STATUS.md) for verification and limitations. The [ML guide](docs/ML_GUIDE.md), [security review](SECURITY_REVIEW.md), and [deployment guide](DEPLOYMENT_GUIDE.md) cover design and operations.

## Engineering additions

The completion pass adds editor/reviewer collaboration, independent version/threshold approvals, separate-partition calibration, voting ensembles, selector comparisons, confidence intervals, model cards, scheduled in-app alerts and a real API playground. The Learning Lab has seventeen worked topics; the DVC pipeline reproduces the public Iris example. PDF/HTML/JSON exports include actual diagnostics.

Images and dependencies are scanned with their severity gates intact. PDF rendering avoids Pillow, LightGBM is disabled pending an upstream fix, and Portfolio training has a hard process boundary. Automatic encrypted backups are active. The first cloud archive was restored successfully in an isolated PostgreSQL 17 database.

Dataset Studio provides a downloadable descriptive quality report, possible leakage warnings and comparison between versions. Training suggests a task for user confirmation and provides a preprocessing template. AutoML records candidate time, fold scores, train–validation gaps and transformed feature counts. Evaluation includes a binary threshold explorer for saved held-out outputs. Optional SHAP groups categorical inputs through the fitted pipeline.

Classification includes soft voting, Logistic Regression, KNN, Decision Tree, Random Forest, Extra Trees, SVM, Gaussian Naive Bayes, AdaBoost, Gradient Boosting and Histogram Gradient Boosting. Regression includes averaging ensembles, Linear and Polynomial Regression, Ridge, Lasso, Elastic Net, Decision Tree, Random Forest, Extra Trees, SVR, KNN and Gradient Boosting. Optional XGBoost is dependency-gated in Full. LightGBM is disabled pending an upstream security fix. Unsupervised methods include K-means, DBSCAN, agglomerative clustering, Gaussian mixtures, Isolation Forest, LOF, One-Class SVM, PCA, t-SNE and optional Full-profile UMAP. The running API catalog determines availability.

Shared database counters enforce weighted request quotas across API instances. New inference keys expire after 30 days by default. Settings supports permanent account deletion or guest reset with confirmation and active-job checks. Scheduled retention removes bounded batches of expired guests and telemetry. Individual dataset and model deletion preserves experiment history.

[Architecture](ARCHITECTURE.md) · [API documentation](API_DOCUMENTATION.md) ·
[Contribution guide](CONTRIBUTING.md) · [Security policy](SECURITY.md) · [Changelog](CHANGELOG.md) ·
[Final completion audit](FINAL_COMPLETION_AUDIT.md)

[Feature Engineering screenshot](docs/screenshots/feature-engineering.png) ·
[Model Training screenshot](docs/screenshots/model-training.png) ·
[Deployment Center screenshot](docs/screenshots/deployment-center.png) ·
[Monitoring screenshot](docs/screenshots/monitoring.png)

## Local setup on Linux

Use Python 3.12 and Node 24. From the repository root run these commands, then open a second terminal in frontend and run npm ci followed by npm run dev.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.lock
cp .env.example .env
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## Local setup on Windows

Use Python 3.12 and Node.js 22.12+ or Node 24. Open two PowerShell terminals in the repository root. In the first terminal, create the virtual environment, install the lockfile, migrate the database, and start the backend.

```powershell
python --version
node --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.lock
Copy-Item .env.example .env
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --port 8000
```

In the second terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open [the local application](http://localhost:5173/) and select **Launch Workspace**. Check [API health](http://localhost:8000/api/health) and [Swagger documentation](http://localhost:8000/api/docs).

Keep private datasets in the ignored `data/` directory and credentials in your local `.env` or the provider’s environment settings.

### Try the workflow

1. Open **Dataset Studio**, select **Iris**, then select **Train a model**. The sample already marks `target` as the class label.
2. Choose **Logistic Regression** and start training. Open the completed run’s evaluation.
3. Choose **Try prediction** and enter an Iris observation. The sample model in Prediction Studio can also autofill a setosa example.
4. Use **Register model** to version the run. In **Deployment Center**, activate that version and create a key to call the generated inference endpoint.

### Docker Compose

Create `.env` from `.env.example` and set a URL-safe `POSTGRES_PASSWORD`. Run this from the repository root:

```powershell
docker compose up --build
```

The default stack exposes the application on port 5173 and API on 8000. PostgreSQL uses a named volume. Container images build the reference experiments ahead of time. The full profile adds Redis, a Celery worker, and persistent MLflow tracking. [Full profile instructions](DEPLOYMENT_GUIDE.md#full-mlops-with-docker-compose)

### Environment

- `MF_DATABASE_URL` selects SQLite or PostgreSQL. PostgreSQL URLs are normalized to the Psycopg driver.
- `MF_CORS_ORIGINS` is a comma-separated list of allowed frontend origins.
- `MF_PROFILE` selects application limits. `demo` uses a bounded local worker by default.
- `MF_MAX_UPLOAD_MB`, `MF_MAX_ROWS`, `MF_MAX_COLUMNS`, and `MF_MAX_JOBS` set resource limits.
- `MF_MAX_DATASET_STORAGE_MB`, `MF_MAX_PREDICTION_ROWS_PER_MINUTE`, and `MF_MAX_ACTIVE_REQUESTS` bound storage, inference rows, and open server requests.
- `MF_ALLOW_GUEST` controls guest session creation. `MF_SEED_DEMO` controls sample generation.
- `MF_BROKER_URL` enables the optional Celery worker. `MF_MLFLOW_URI` enables MLflow tracking. `MF_REQUIRE_POSTGRES_TLS` turns on the production transport and HTTPS-origin checks.
- `VITE_API_URL` is an optional build-time URL ending in `/api` for a separately hosted frontend. Local Vite and Docker use a same-origin proxy.

## Architecture

```mermaid
flowchart LR
    UI[React workspace] --> API[FastAPI]
    API --> DB[(PostgreSQL or SQLite)]
    API --> QUEUE[Bounded training queue]
    QUEUE --> PIPE[scikit-learn pipelines]
    PIPE --> DB
    QUEUE -. Full profile .-> WORKER[Redis and Celery]
    WORKER --> PIPE
    PIPE -. Full profile .-> TRACK[MLflow]
    DB --> API
```

```mermaid
flowchart LR
    D[Validate and version dataset] --> S[Split rows]
    S --> T[Training and fold-level preprocessing]
    S --> V[Validation]
    S --> H[Held-out test]
    T --> V
    V --> R[Select winner and refit on train plus validation]
    R --> H
    H --> A[Save fitted pipeline and evaluation]
    A --> I[Validated inference]
```

```mermaid
erDiagram
    USERS o|--o| WORKSPACES : owns
    WORKSPACES ||--o{ SESSION_TOKENS : grants
    WORKSPACES ||--o{ DATASETS : owns
    DATASETS ||--o{ DATASET_VERSIONS : has
    WORKSPACES ||--o{ TRAINING_JOBS : submits
    DATASET_VERSIONS ||--o{ TRAINING_JOBS : trains_on
    TRAINING_JOBS ||--o| EXPERIMENTS : produces
    EXPERIMENTS ||--o{ EXPERIMENT_METRICS : records
    WORKSPACES ||--o{ MODELS : owns
    MODELS ||--o{ MODEL_VERSIONS : has
    EXPERIMENTS ||--o{ MODEL_VERSIONS : supplies
    MODEL_VERSIONS ||--o| DEPLOYMENTS : activates
    EXPERIMENTS ||--o{ PREDICTIONS : serves
    DEPLOYMENTS o|--o{ PREDICTIONS : receives
    WORKSPACES ||--o{ API_KEYS : issues
    WORKSPACES ||--o{ ACTIVITY_LOGS : records
    EXPERIMENTS ||--o{ MONITORING_EVENTS : supports
```

## Verification

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m alembic check
Set-Location frontend
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

The browser tests start their own backend and SQLite database. Set `MF_CHROME_PATH` to an installed Chromium-based browser if using one in place of the Playwright download. Set `MF_CAPTURE=1` when refreshing the screenshots.

### Known limits

- The free Portfolio deployment passed bounded hosted acceptance. Sleeping services, provider quotas and the limited size of the capacity tests restrict the deployment to portfolio use. [Cloud setup and acceptance checklist](DEPLOYMENT_GUIDE.md)
- The portfolio tier is for short, CPU-only experiments. The Full profile adds process-level worker ceilings, while shared edge rate limiting and operational monitoring remain rollout work.
- Multiclass curves and threshold diagnostics appear on newly evaluated runs. Reproduce older runs to populate them. SMOTE supports numeric classification. SHAP supports bounded numeric and categorical input schemas in the Full profile.
- Signed-in model and dataset deletion preserves experiment history. Full workspace erasure removes owned records. Automatic retention runs on an active service. Operators can review policy counts with the dry-run command. [Security review](SECURITY_REVIEW.md)
- Scheduled in-app alerts, optional UMAP, DVC reproducibility, reviewer approvals, calibration, ensembles and the API playground are implemented. The six-hour maintenance workflow checks for a daily encrypted backup. [Verified scope and limits](PROJECT_STATUS.md)

## Dataset attribution and license

The sample catalog loads the local toy datasets bundled with [scikit-learn](https://scikit-learn.org/stable/datasets/toy_dataset.html). The repository keeps code and provenance rather than additional raw dataset copies.

- **Iris** by R. A. Fisher, distributed through the UCI Machine Learning Repository. [Original dataset](https://archive.ics.uci.edu/dataset/53/iris)
- **Wine** by M. Forina and colleagues, distributed through the UCI Machine Learning Repository. [Original dataset](https://archive.ics.uci.edu/dataset/109/wine)
- **Breast Cancer Wisconsin (Diagnostic)** by W. Wolberg and colleagues. [Original dataset](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic)
- **Diabetes regression** from the data used by Efron, Hastie, Johnstone, and Tibshirani. [Loader and source references](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_diabetes.html)

Medical examples are for education and require independent clinical validation before any clinical use. Project code is distributed under the [MIT License](LICENSE). Upstream dataset and library terms apply to their respective materials.
