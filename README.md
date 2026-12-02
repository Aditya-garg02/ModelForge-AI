# ModelForge AI

**From Raw Data to Production Intelligence.**

![React](https://img.shields.io/badge/React-19-20232a?logo=react)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?logo=fastapi)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.8-f89939?logo=scikitlearn)
![License](https://img.shields.io/badge/license-MIT-8b6de8)

ModelForge AI is an end-to-end ML workspace for a B.Tech AI/ML project and portfolio. Upload a dataset, explore and prepare it, train candidates, inspect held-out results, register a fitted pipeline, and run inference. A guest workspace opens with four reference datasets and experiments trained from those datasets on the first server startup. Guest sessions have separate writable data and no shared credentials.

![ModelForge AI workspace showing actual sample experiments](docs/screenshots/workspace.png)

[Landing page](docs/screenshots/landing.png) · [Held-out evaluation](docs/screenshots/evaluation.png) · [Learning Lab on mobile](docs/screenshots/learning-mobile.png)

## What you can do

- Upload CSV, XLSX, or row-oriented JSON. Compare dataset versions and inspect profile statistics, target balance, and feature correlations.
- Train classification, regression, clustering, anomaly detection, and dimensionality reduction estimators. Preview preprocessing recipes, run AutoML, or search bounded estimator parameters using grid, random, or Optuna searches.
- Inspect holdout scores, confusion matrices, binary ROC and precision–recall curves, residuals, and feature importance. Export experiment details in PDF, HTML, CSV, and JSON.
- Reproduce a run, version its artifact, assign champion or challenger aliases, and activate an API-key-protected deployment on the application backend.
- Run single and batch inference. Record observed labels, view drift statistics, and explicitly register and promote a retrained candidate.
- Work through interactive ML demonstrations and viva questions. The beginner-friendly NumPy implementations live in [education.py](ml_engine/education.py).

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for milestone scope and verification, [the ML implementation guide](docs/ML_GUIDE.md) for details, and [the deployment guide](docs/DEPLOYMENT.md) for the two infrastructure profiles.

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

The default stack exposes the application on port 5173 and API on 8000. PostgreSQL uses a named volume. The full profile adds Redis, a Celery worker, and persistent MLflow tracking. Follow the [full profile instructions](docs/DEPLOYMENT.md) to configure it.

### Environment

- `MF_DATABASE_URL` selects SQLite or PostgreSQL. PostgreSQL URLs are normalized to the Psycopg driver.
- `MF_CORS_ORIGINS` is a comma-separated list of allowed frontend origins.
- `MF_PROFILE` selects application limits. `demo` uses a bounded local worker by default.
- `MF_MAX_UPLOAD_MB`, `MF_MAX_ROWS`, `MF_MAX_COLUMNS`, and `MF_MAX_JOBS` set resource limits.
- `MF_ALLOW_GUEST` controls guest session creation. `MF_SEED_DEMO` controls sample generation.
- `MF_BROKER_URL` enables the optional Celery worker. `MF_MLFLOW_URI` enables MLflow tracking.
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

## Dataset attribution and license

The sample catalog loads the local toy datasets bundled with [scikit-learn](https://scikit-learn.org/stable/datasets/toy_dataset.html). The repository keeps code and provenance rather than additional raw dataset copies.

- **Iris** by R. A. Fisher, distributed through the UCI Machine Learning Repository. [Original dataset](https://archive.ics.uci.edu/dataset/53/iris)
- **Wine** by M. Forina and colleagues, distributed through the UCI Machine Learning Repository. [Original dataset](https://archive.ics.uci.edu/dataset/109/wine)
- **Breast Cancer Wisconsin (Diagnostic)** by W. Wolberg and colleagues. [Original dataset](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic)
- **Diabetes regression** from the data used by Efron, Hastie, Johnstone, and Tibshirani. [Loader and source references](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_diabetes.html)

Medical examples are for education and require independent clinical validation before any clinical use. Project code is distributed under the [MIT License](LICENSE). Upstream dataset and library terms apply to their respective materials.
