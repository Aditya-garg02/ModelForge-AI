# ModelForge AI deployment guide

The Portfolio profile runs a static Vite frontend, a single CPU-only FastAPI service, and PostgreSQL. The image trains the reference models during its build and copies the reference records into a new database at startup. User datasets, metrics, and model artifacts reside in the database. The Full MLOps profile adds Redis-backed Celery and a private MLflow tracking server.

## Provider limits checked December 3, 2026

- **Render Free** lists 0.1 CPU, 512 MB RAM, 750 free instance hours per workspace per month, and spin-down after 15 minutes of inactivity. Its local filesystem is ephemeral. The default service hostname supports HTTPS. [Instance types](https://render.com/docs/blueprint-spec) · [Free plan limits](https://render.com/docs/free) · [Web services](https://render.com/docs/web-services)
- **Neon Free** lists 1 GB of storage and 100 compute-unit hours per project per month. Dataset versions and model artifacts use that storage. Use an SSL-enabled connection string and check quota before sharing the demo widely. [Neon pricing](https://neon.com/pricing) · [Connection instructions](https://neon.com/docs/connect/connect-from-any-app)
- **Vercel Hobby** is intended for personal, non-commercial use. Vite reads its API URL at build time. The SPA rewrite in `frontend/vercel.json` preserves direct links to workspace pages. [Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite)

## Publish the portfolio demo after approval

1. **GitHub.** Sign in to GitHub, create an empty repository, and choose its visibility. A private source repository can serve a public demo after Vercel and Render are granted access. From the project root, add the actual repository URL as `origin`, then push `main`. Authenticate in the browser if Git asks. Keep your GitHub, Neon, Render, and Vercel credentials in their own account screens.

   ```powershell
   git status
   git remote add origin https://github.com/YOUR_GITHUB_USERNAME/YOUR_REPOSITORY.git
   git push -u origin main
   ```

2. **Vercel.** Open the dashboard, select **Add New → Project**, then import the repository. Authorize access in GitHub if requested. Choose **Vite** and set **Root Directory** to `frontend`. Create the initial deployment so Vercel assigns its production hostname. Copy the exact HTTPS origin from the deployment, with the trailing slash removed. Workspace requests begin after the API connection in step 5.
3. **Neon.** Create a project on the Free plan. From **Connect**, copy the database connection string for the production branch with TLS enabled. Use a dedicated ModelForge role with permission to create and migrate the schema. Copy the value directly into Render. Keep the database password out of Vercel, Git, screenshots, and chat.
4. **Render.** Select **New → Blueprint** and connect the same GitHub repository. Review the proposed resources and confirm that the only provisioned resource is the Free Docker web service in `render.yaml`. Enter the Neon connection string under `MF_DATABASE_URL`. Enter the exact Vercel HTTPS origin under `MF_CORS_ORIGINS`. The backend refuses to start with a non-PostgreSQL database, PostgreSQL without TLS, or a non-HTTPS CORS origin in this profile. Wait for `/api/health` to return an operational status and connected database.
5. **Connect the frontend.** Add `VITE_API_URL` in Vercel’s **Settings → Environment Variables**, for the **Production** environment. Use the HTTPS Render hostname followed by `/api`. Redeploy so the variable is included in the build. Keep preview URLs out of the production CORS allowlist unless you intend to authorize them.
6. **Verify before sharing.** Use the checklist below. Add the observed frontend URL to the README only after the checks pass.

Only the operator can complete provider sign-in, GitHub authorization, app setup, and secret entry. The repository has local commits. Its cloud URL is pending.

## Portfolio acceptance checklist

- Open the frontend HTTPS origin in a private browser session. Refresh a deep URL such as `/workspace/datasets` and confirm it remains on that route.
- Open the backend HTTPS `/api/health` and `/api/docs`. Verify the deployed database is Neon and the health response shows `demo` and `connected`.
- Launch a guest workspace, run inference against the pre-trained Iris sample, then upload a small public CSV and complete the classification workflow. Check single and batch prediction.
- Keep the same browser session. Restart the Render service from its dashboard, wait for health, then reopen the uploaded dataset and saved model and repeat inference. Check the service logs for migration errors.
- Repeat from a second network. Check authentication throttling and verify the exact allowed frontend origin during real proxy traffic. Watch memory, request latency, database storage, and cold start behavior.
- Add the verified URL to the README and document the date, observed results, and plan.

## Full MLOps with Docker Compose

Install Docker Desktop with the Linux engine running. From the repository root, copy `.env.example` to `.env`. Generate a URL-safe local PostgreSQL password with `[guid]::NewGuid().ToString('N')` and put it under `POSTGRES_PASSWORD`. Configure the Full profile in the same file:

```dotenv
MF_PROFILE=full
MF_DOCKER_TARGET=full
MF_BROKER_URL=redis://redis:6379/0
MF_MLFLOW_URI=http://mlflow:5000
```

```powershell
docker compose --profile full up --detach --build --wait
docker compose --profile full ps
docker compose --profile full exec -T backend python -m alembic check
```

Open [the local workspace](http://127.0.0.1:5173/) or [local MLflow](http://127.0.0.1:5000/). PostgreSQL and Redis use private Compose networking. The tracking server accepts its internal hostname and the default loopback hostnames. When you remap its host port for an isolated test, set `MF_MLFLOW_ALLOWED_HOSTS` to the exact new loopback host and port plus `mlflow:5000`. Back up the tracking volume before bringing an older MLflow database forward. [MLflow 3.18 upgrade notes](https://github.com/mlflow/mlflow/releases/tag/v3.18.0)

Run the infrastructure smoke test only against a disposable Compose project. It creates test data and restarts all services in that project.

```powershell
docker compose -p modelforge-smoke --profile full up --detach --build --wait
python infrastructure/compose_smoke.py --project modelforge-smoke
docker compose -p modelforge-smoke --profile full down
```

The normal `docker compose up --build` command starts the lightweight profile without a Redis worker or tracking service. Use separate localhost port overrides when the main and smoke stacks need to run together.

## Operating boundaries

The Portfolio profile is configured for one API instance. Training checks time and cancellation between estimator calls. The Full worker also has process-level Celery time limits. Application rate limits are local to each API process. Effective client identity behind a provider proxy must be validated using that provider’s supported trusted proxy configuration.

A successful online migration requires a Neon role with DDL access. Database-backed demo storage is bounded per workspace. A higher-volume release still needs backups, monitoring for total database usage, rate limiting at a shared edge, durable external model artifacts, and an operator-run retention schedule. The retention command defaults to a preview.

```powershell
.\.venv\Scripts\python.exe -m backend.app.retention
```

Once the operator has reviewed the proposed counts and confirmed the database, `--apply` performs the bounded deletion. Soft-deleting a dataset or model hides it and preserves its associated historical records for audit. See [security review](SECURITY_REVIEW.md) for remaining production gates.
