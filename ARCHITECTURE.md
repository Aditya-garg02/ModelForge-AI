# ModelForge AI architecture

The React workspace calls FastAPI through a same-origin proxy locally or an exact configured HTTPS origin in cloud deployments. The API resolves the active workspace and actor from the session. A membership check limits access to the current role. Dataset, experiment, registry, deployment, prediction, scheduling and notification queries use this workspace. The shared reference workspace is read-only.

## Data and model workflow

CSV, XLSX and JSON are validated and normalized into compressed database blobs. Dataset versions store a profile alongside the data. Quality guidance describes the selected version and requires users to confirm the semantic ML task.

The training engine separates test data before fitting. When sigmoid calibration is selected, it also reserves a calibration partition before candidate comparison. Each fold fits its own preprocessing and estimator pipeline. Candidates share the same splits and selection uses validation performance. The engine refits the winning pipeline on training and validation rows, fits any requested calibrator on the reserved rows and evaluates on the held-out test partition. Numeric SMOTE applies only to training folds. Feature recipes, encoders, imputers, selectors, estimators and any calibrator stay in one fitted artifact.

Unsupervised diagnostics state that they describe fitted data. DBSCAN, agglomerative clustering and t-SNE cannot be activated for out-of-sample prediction. Models and datasets originate in the platform. The API does not accept uploaded serialized model files.

## Runtime profiles

The free Portfolio profile uses one API instance. A single coordinator launches a disposable training process with cancellation and a hard deadline. PostgreSQL stores datasets and model artifacts. The image prepares public reference models at build time. Background tasks process due monitors and clean up expired records while the service is awake.

The local Full profile dispatches training through Redis to Celery. PostgreSQL records lifecycle state, configuration, results and artifact bytes. MLflow mirrors completed runs and artifacts when enabled. The broker stays private and the tracking UI binds to loopback. Optional SHAP, UMAP and XGBoost belong to Full.

## Shared state and lifecycle

Request quotas use atomic database upserts into fixed-window rate buckets. Counter keys are digests and never contain raw tokens. All API instances share reservations in the same datastore. PostgreSQL advisory transactions serialize job admission and account erasure. Retention runs acquire a separate advisory lock so concurrent API maintenance threads do not delete the same batch.

Account erasure requires the current password and matching workspace name. Guests can reset their own workspace. Active jobs block erasure. The transaction removes dependent rows in foreign-key order and revokes sessions and keys. Soft deletion of individual datasets or registry models preserves lineage. Database backups and operator policy cover historical data.

## Reviews, monitoring and recovery

The owner can require independent approval. Requests bind the version and optional binary threshold together. An owner or reviewer other than the requester can approve. A different threshold requires a matching approval. Revocation removes the member's workspace sessions and API keys.

Drift, latency and error checks write monitoring history and deduplicated in-app notifications. GitHub Actions can request bounded maintenance using a short-lived identity restricted to this repository and workflow on main. The job checks storage, prunes expired records and runs due monitors. The first successful run on each UTC date streams a PostgreSQL dump through age encryption into a private Neon object. Later runs check whether the daily object exists. The workflow fails on an unconfirmed backup. The private recovery key stays local and outside Git. The bucket and database share a Neon project, so this arrangement does not protect against loss of the entire provider account. Free-service sleep can delay scheduled tasks.

Fixed-window quotas can admit a short burst across a window boundary. The public service uses the socket peer for unauthenticated limits and ignores caller-provided forwarding headers. People behind the same proxy can share those limits.
