# Deployment

ModelForge has a small single-instance portfolio profile and a full Compose profile. The portfolio profile tolerates a restart with durable Postgres data. Its in-process training queue uses one worker, and interrupted jobs are marked failed on restart for manual retry.

## Portfolio demo on Vercel, Render, and Neon

Provider terms checked on December 2, 2026.

- Render’s free web service has 512 MB RAM, spins down after 15 idle minutes, and has ephemeral filesystem storage. Cold starts and monthly free instance hours apply. [Render free limits](https://render.com/docs/free) · [Render Blueprint instance types](https://render.com/docs/blueprint-spec)
- Neon lists 1 GB of database storage and 100 compute-unit hours per project per month on Free. The repository stores capped version data and model artifacts in Postgres, so track storage before opening access broadly. [Neon pricing](https://neon.com/pricing)
- Vercel provides a Hobby plan for personal non-commercial projects. Vite environment values must be present at build time. A rewrite serves the SPA on direct workspace links. [Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite)

### Account and configuration steps

1. Create a GitHub repository under your account with your chosen visibility. Push the local milestone commit from your own authenticated session. Authorize repository access for Render and Vercel.
2. Sign in to Neon and create a free Postgres project. From **Connect**, copy your connection string using a dedicated application role and SSL. Keep it outside Git.
3. Sign in to Render and choose **New → Blueprint**. Select your repository and use its `render.yaml`. Supply the Neon connection string as `MF_DATABASE_URL`. Set `MF_CORS_ORIGINS` to the production Vercel URL once it is allocated. During setup you can update this environment variable and redeploy Render.
4. Sign in to Vercel and import the repository. Set Root Directory to `frontend`, select Vite, and set the production environment variable `VITE_API_URL` to the Render origin followed by `/api`. Deploy and enter the exact Vercel frontend origin into Render’s CORS configuration.
5. Visit the Render health endpoint at `/api/health`. From the Vercel URL, launch a fresh browser guest session, train a small sample, open the result, and make a prediction. Check refresh on a direct workspace route. Record the live URL only after these checks succeed.

The Blueprint targets the last, demo Docker stage. A free-tier smoke test with actual data and host resource monitoring is still required. Keep dataset uploads small in the portfolio profile. Neon should back the public app so neither the database nor inference depends on a laptop or container-local files.

The guest and account rate limits use the client address reported by Uvicorn. Confirm the platform’s trusted proxy addresses before accepting forwarded client IP headers, and check signup from two independent networks during acceptance testing.

## Full MLOps profile

Set these values in `.env` alongside the generated Postgres password:

```dotenv
MF_PROFILE=full
MF_DOCKER_TARGET=full
MF_BROKER_URL=redis://redis:6379/0
MF_MLFLOW_URI=http://mlflow:5000
```

Run:

```powershell
docker compose --profile full up --build
```

The queue uses a single Celery worker process, Redis as its broker, and the relational database as its source of job and experiment state. The worker enforces a process-level time ceiling, and long-interrupted jobs become eligible for retry. The optional MLflow UI is exposed on local port 5000 and mirrors the application’s training configuration, metrics, and pipeline artifact. Its tracking volume is local to Compose. The locked Linux CPU build targets x86-64. For production, keep Redis and MLflow on a private network, configure authentication and external backups, and move high-volume artifacts to object storage.

## Serving and promotion

Activating a version creates an inference route on the existing API under `/api/inference/{deployment_id}`. Routes expose `info`, `schema`, `health`, `predict`, and `batch`. Deployments stay pinned to their selected version. Moving the champion alias changes registry metadata. Activating a new deployment is a separate explicit action. Inference keys are stored as hashes and displayed once.

The public endpoint is pending account connection and live end-to-end verification.
