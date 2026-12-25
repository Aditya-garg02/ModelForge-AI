# ModelForge AI deployment guide

The Portfolio profile runs a static Vite frontend, a single CPU-only FastAPI service, and PostgreSQL. The image trains the reference models during its build and copies the reference records into a new database at startup. User datasets, metrics, and model artifacts reside in the database. The Full MLOps profile adds Redis-backed Celery and a private MLflow tracking server.

## Verified Portfolio deployment · December 25, 2026

The [live app](https://modelforge-ai-eight.vercel.app) runs on Vercel Hobby under aditya-garg02. It imports the existing GitHub main branch with frontend as its root. VITE_API_URL is https://modelforge-api-ljqd.onrender.com/api. The [backend health endpoint](https://modelforge-api-ljqd.onrender.com/api/health) confirms operational, connected and demo. The backend is a Render Free Docker service in the owner's My Workspace in Singapore. The modelforge-ai PostgreSQL 17 project uses the connected Neon Free organization in Singapore, fixed at 0.25 CU with default idle suspension.

The owner explicitly approved transferring the Neon connection string and password into Render's protected MF_DATABASE_URL setting. MF_REQUIRE_POSTGRES_TLS is true. MF_CORS_ORIGINS is exactly https://modelforge-ai-eight.vercel.app. The Docker command is sh /app/start-backend.sh. The initial quoted shell wrapper failed under Render's command parsing and was removed. The database credential remains outside Git, logs and frontend settings.

The connected Render tool created the service directly using the settings in render.yaml. Auto-deploy is off. Future backend releases need an explicit deployment from Render's Manual Deploy menu or the connected deploy tool. Vercel project creation through its connected tool returned 403, so the signed-in dashboard completed the GitHub import after the owner installed the application and verified the account. Source application commit e6c06ec passed hosted GitHub application and Compose checks. Read-only Vercel tool visibility remained incomplete, while its dashboard showed production deployment success.

Hosted acceptance verified classification upload-to-inference, API-key serving, cross-workspace rejection, public browser prediction and byte-identical dataset/model persistence through a new Render deployment. This is bounded portfolio evidence. The subsequent security release passed GitHub's advisory gates. Larger-scale capacity tests and periodic disaster recovery drills remain operational work. Keep the direct Neon connection for startup Alembic migration and this single API instance. Neon Free creation must omit custom suspension settings. [Neon plan limits](https://neon.com/docs/introduction/plans) · [Render deploy behavior](https://render.com/docs/deploys)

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

The account owner completes interactive provider sign-in or Git OAuth confirmation. Keep secrets in provider settings. Publication and the bounded hosted acceptance above are complete. The checklist below supports future releases and distinguishes additional operational verification.

## Portfolio acceptance checklist

- Open the frontend HTTPS origin in a private browser session. Refresh a deep URL such as `/workspace/datasets` and confirm it remains on that route.
- Open the backend HTTPS `/api/health` and `/api/docs`. Verify the deployed database is Neon and the health response shows `demo` and `connected`.
- Launch a guest workspace, run inference against the pre-trained Iris sample, then upload a small public CSV and complete the classification workflow. Check single and batch prediction.
- Keep the same browser session. Restart the Render service from its dashboard, wait for health, then reopen the uploaded dataset and saved model and repeat inference. Check the service logs for migration errors.
- Repeat from a second network. Check authentication throttling and verify the exact allowed frontend origin during real proxy traffic. Watch memory, request latency, database storage, and cold start behavior.
- Add the verified URL to the README and document the date, observed results, and plan.

## Cost and publication decisions

The owner confirmed public publication of Aditya-garg02/ModelForge-AI with MIT, authorized free deployment and approved the Render credential transfer. Source publication and bounded Portfolio deployment acceptance are complete. Production limitations are recorded above.

The refreshed official Render compute reference lists a Free web service with 0.1 CPU and 512 MB. Free web services sleep when inactive. Workers and dedicated scheduled compute require a paid plan. Full MLOps also requires continuously available broker, worker and private tracking resources. These are excluded from the free portfolio proposal. [Render compute plans](https://render.com/docs/compute-plans) · [Free limitations](https://render.com/docs/free)

The deployed portfolio uses Vercel Hobby, one Render Free web service and Neon Free PostgreSQL, within their current terms and quotas. Neon lists 1 GB database storage and 100 CU-hours monthly per Free project. Confirm quota and commercial-use requirements in each dashboard before approving creation. Optional S3 storage, paid Redis, continuous workers, cron services and upgraded databases require separate cost approval. [Neon pricing](https://neon.com/pricing) · [Vercel Hobby terms](https://vercel.com/docs/plans/hobby)

No S3 adapter is configured in application code. Database blobs provide durable dataset and artifact storage for the bounded profile. A future object-storage adapter must use private keys, workspace-scoped object names, server-side authorization and database references with retry-safe commit and cleanup behavior.

## Backup, recovery and rollback

Run the backup tool only against the intended Compose project with writes paused for the comparison. It writes a private compressed dump under ignored data/backups. Add --verify-restore to create a new uniquely named database and compare restored dataset, experiment and artifact-byte totals. It never overwrites the live database. Preserve the recovery database for inspection, then remove it only after confirming its name and contents.

```powershell
python infrastructure/database_backup.py --project modelforge --verify-restore
```

Store production backups outside the application host with restricted access and encryption, define a retention policy and run periodic recovery drills. Use Neon's supported backup or point-in-time recovery features according to the selected plan. Local dump verification establishes the application schema exercise.

Configure a protected production environment in GitHub before using deploy.yml. Store provider deploy hooks as RENDER_DEPLOY_HOOK and VERCEL_DEPLOY_HOOK environment secrets and set PUBLIC_API_ORIGIN as an environment variable. The manual workflow triggers hooks and polls health. It requires provider-specific deploy-status review and hosted browser acceptance before release is approved.

On a faulty release, select the previous successful deployment in the provider dashboards and redeploy the matching Git commit. Prefer backward-compatible migrations. If a schema change prevents the previous version from running, restore into a new database, validate it, and switch configuration during a maintenance window. Never downgrade or overwrite the live database automatically.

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

Automatic retention runs every 3,600 seconds while an API instance is active. Configure MF_AUTOMATIC_RETENTION and MF_RETENTION_INTERVAL_SECONDS. It deletes bounded batches of eligible expired guests, expired sessions, counters and telemetry. Sleeping Free services do not run maintenance. A strict wall-clock schedule requires a separate scheduled process. The manual retention command defaults to a preview.

Request quotas use atomic shared database counters with fixed windows. Configure MF_MAX_ARTIFACT_STORAGE_MB to cap stored model artifacts per workspace. Portfolio runs one API instance with its local training executor. Multiple API instances require the Full broker/worker topology for correct training ownership and recovery.

The Portfolio profile is configured for one API instance. Training checks time and cancellation between estimator calls. The Full worker also has process-level Celery time limits. Application rate limits use shared database counters. Effective client identity behind a provider proxy must be validated using that provider’s supported trusted proxy configuration.

A successful online migration requires a Neon role with DDL access. Database-backed demo storage is bounded per workspace. A higher-volume release still needs backups, monitoring for total database usage, rate limiting at a shared edge, durable external model artifacts, and an operator-run retention schedule. The retention command defaults to a preview.

```powershell
.\.venv\Scripts\python.exe -m backend.app.retention
```

Once the operator has reviewed the proposed counts and confirmed the database, `--apply` performs the bounded deletion. Soft-deleting a dataset or model hides it and preserves its associated historical records for audit. See [security review](SECURITY_REVIEW.md) for remaining production gates.


## Current operational update

The public app stays Vercel Hobby + Render Free + Neon Free. The API remains in My Workspace with exact HTTPS CORS, TLS PostgreSQL and the Portfolio target. The optional Full stack is local; do not buy a worker to reproduce it.

Use MF_ISOLATE_TRAINING=true and MF_MAX_TOTAL_STORAGE_MB=256 for the bounded public deployment. ASGI proxy parsing is disabled. Keep MF_TRUSTED_CLIENT_HEADER=none unless the actual private ingress and edge-header replacement have been verified.

The public maintenance workflow uses GitHub OIDC and requires MF_MAINTENANCE_ENABLED=true. No database password is stored in GitHub. It runs six-hour bounded retention/monitoring/storage checks and creates at most one configured encrypted backup daily.

### Automatic backups

The active workflow is scheduled at 00:43, 06:43, 12:43 and 18:43 UTC. The first successful run per UTC date creates an age-encrypted PostgreSQL archive. Later runs confirm that day's object exists. GitHub reports a failure if the backend cannot confirm either a saved archive or the existing daily object. GitHub scheduling can be delayed, and active training can defer a backup. Check the [maintenance history](https://github.com/Aditya-garg02/ModelForge-AI/actions/workflows/maintenance.yml) and retry via Run workflow on main after training completes. Check that scheduled Actions remain enabled if the repository is inactive.

The private Neon bucket and database share the same project. Render holds AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY as protected service settings alongside AWS_DEFAULT_REGION, AWS_ENDPOINT_URL_S3, MF_BACKUP_BUCKET and the public recipient MF_BACKUP_PUBLIC_KEY. Keep the private recovery identity offline and retain a separate secure copy. The public recipient alone cannot decrypt an archive.

Rotate the credential before December 24, 2027 at 18:00 UTC. Issue a new storage-read/write pair on the same branch, update only the protected access pair on Render and deploy. Confirm a new daily upload with the replacement before retiring the superseded credential. A same-day skip confirms read access only. If the encryption recipient changes, keep each prior private key for the lifetime of archives encrypted to it.

The archive is capped at 32 MiB and the dump and encryption step is limited to 90 seconds. Both limits are independent of the larger application data quota. A successful new upload prunes dated objects older than the seven-day window. Missed runs can leave fewer restore points. Monitor growth and periodically test decryption and restoration of a fresh archive.

To recover, use infrastructure/restore_encrypted_backup.py with an encrypted archive, the local identity and an isolated Compose project. It creates a new mf_recovery_* database. It does not restore over production. Seven 32-MiB daily archives fit within the documented free storage allowance. Provider restore history, cold starts and schedule guarantees remain governed by the free plan.
