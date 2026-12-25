# ModelForge AI architecture

The React workspace calls the FastAPI API through a same-origin proxy locally or an exact configured HTTPS origin in cloud deployments. Authenticated requests resolve a workspace before looking up datasets, experiments, registry versions, deployments and prediction history.

## Data and model workflow

CSV, XLSX and JSON are validated and normalized into compressed database blobs. Dataset versions store a profile alongside the data. Quality guidance describes the selected version and requires users to confirm the semantic ML task.

The training engine splits supervised data before fitting. Cross-validation fits a separate preprocessing and estimator pipeline per fold. Candidate selection uses validation performance. The selected estimator is rebuilt on training plus validation rows, then evaluated once on the held-out test partition. Numeric SMOTE is training-only and stays in the serialized pipeline. Feature recipes, encoders, imputers, selectors and estimators use one fitted artifact.

Unsupervised diagnostics state that they describe fitted data. DBSCAN, agglomerative clustering and t-SNE cannot be activated for out-of-sample prediction. Models and datasets originate in the platform. The API does not accept uploaded serialized model files.

## Runtime profiles

The Portfolio profile uses one API instance and a bounded single-thread training executor. PostgreSQL stores datasets and model artifacts. The image prepares public reference models at build time. A stoppable maintenance thread performs bounded cleanup after each configured interval.

The Full profile dispatches training through Redis to Celery. PostgreSQL records lifecycle state, configuration, results and artifact bytes. MLflow mirrors completed runs and artifacts when enabled. MLflow and the broker remain private in hosted deployments. Optional SHAP and boosted estimators belong to the Full dependencies.

## Shared state and lifecycle

Request quotas use atomic database upserts into fixed-window rate buckets. Counter keys are digests and never contain raw tokens. All API instances share reservations in the same datastore. PostgreSQL advisory transactions serialize job admission and account erasure. Retention runs acquire a separate advisory lock so concurrent API maintenance threads do not delete the same batch.

Account erasure requires the current password and matching workspace name. Guests can reset their own workspace. Active jobs block erasure. The transaction removes dependent rows in foreign-key order and revokes sessions and keys. Soft deletion of individual datasets or registry models preserves lineage. Database backups and operator policy cover historical data.

## Operational constraints

The Portfolio executor checks budgets between estimator calls. Celery adds process time limits. Fixed-window quotas can admit a burst across a window boundary and depend on authenticated workspace identity or a correctly configured trusted proxy client address. A global edge remains appropriate for broad public exposure.

An external S3 adapter, independent approver roles, notification delivery and provider-specific backup automation remain extensions. Database artifact storage already survives filesystem resets.
