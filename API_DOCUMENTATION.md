# ModelForge AI API

The API root is /api. The running service provides /api/docs, /api/redoc and /api/openapi.json. The local Swagger URL is http://127.0.0.1:8000/api/docs. The live root is https://modelforge-api-ljqd.onrender.com/api and the live Swagger reference is https://modelforge-api-ljqd.onrender.com/api/docs.

## Authentication

POST /auth/guest creates an isolated guest workspace. POST /auth/register and POST /auth/login accept email and password. A successful response returns a bearer token. Send it in the Authorization header on workspace requests. GET /auth/me identifies the current workspace. DELETE /auth/session revokes the session.

DELETE /auth/workspace accepts confirmation with the exact current workspace name and password for signed-in accounts. It removes the account and owned workspace data transactionally. Guests omit the password. Active training returns 409 and incorrect credentials return 401.

## Datasets and training

GET and POST /datasets list and upload files. POST /datasets/{id}/versions saves another bounded version. PATCH /datasets/{id} changes name or target. DELETE hides the owned dataset.

GET /datasets/versions/{id}/quality accepts an optional target and report=true for a JSON attachment. Its score is descriptive. GET /datasets/versions/{id}/compare/{other_id} compares two owned or reference versions of the same dataset. GET /datasets/versions/{id}/explore supplies chart data and GET /download returns a safe CSV. POST /datasets/preprocessing previews a recipe.

GET /algorithms is the authoritative runtime catalog. POST /jobs accepts TrainingConfig from the OpenAPI schema, including dataset_version_id, task, target, algorithm or AutoML mode, seed, split sizes, pipeline options and bounded optimization inputs. GET /jobs/{id} reports progress. POST /jobs/{id}/cancel requests cancellation and POST /retry creates a fresh attempt.

## Experiments and inference

GET /experiments and /experiments/{id} return stored results and configuration. POST /experiments/{id}/reproduce requeues the saved configuration. SHAP is gated by the Full profile and signed-in access. Report downloads use /experiments/{id}/report/{format}.

Registry, deployment, prediction, monitoring and key routes are documented with exact request bodies in OpenAPI. POST /keys accepts name and optional expires_days from 1 to 90, default 30. The secret appears once. DELETE /keys/{id} revokes it. Legacy keys retain their prior expiry behavior and should be replaced.

Active serving routes use /inference/{deployment_id}/info, /schema, /health, /predict and /batch with an X-API-Key header. Workspace ownership and active deployment state are checked before model loading. The deployed schema is the fitted input schema. Prediction probabilities have no established calibration guarantee.

## Errors and limits

401 means missing, expired or invalid credentials. 403 means the profile disallows an operation. 404 also protects access to other users' resources. 409 denotes a lifecycle or concurrency conflict. 413 rejects an oversized request. 422 describes invalid input. 429 returns Retry-After for a shared weighted quota. 503 reports a datastore failure without database credentials.

See the server's OpenAPI document for complete paths, supported methods, response fields and validation bounds.


## Collaboration, calibrated serving and operations

- GET /collaboration/workspaces and POST /collaboration/switch/{id} select an accessible workspace. GET /members, POST /invitations, POST /invitations/accept and DELETE /members/{user_id} live under /collaboration.
- Owners manage policy through GET/PATCH /collaboration/policy. GET/POST /collaboration/reviews and POST /reviews/{id}/decision provide independent version/threshold approval. Reviewers cannot mutate datasets/models; editors cannot approve; self-approval is denied.
- TrainingConfig adds calibration (none/sigmoid), ensemble and compare_selectors. Calibration reserves rows before selection. Result metadata includes the chosen candidate, selector, calibration rows and held-out intervals.
- PUT /deployments/{version_id} accepts optional threshold for binary classifiers. When review policy is active, approval must match the exact version and threshold.
- GET /models/{id}/card exports model metadata and configuration. Report JSON contains configuration, experiment and charts. PDF/HTML/JSON accept include_shap=true in Full and return a clear validation error when that optional dependency is unavailable.
- GET/POST /operations/schedules and POST /operations/schedules/{id}/run control bounded monitoring. GET /operations/notifications and POST /notifications/{id}/read provide scoped delivery history and acknowledgement.
- POST /maintenance is operator-only GitHub OIDC, not a workspace session route. It runs bounded retention, due monitoring, storage-budget checks and a configured encrypted daily backup. Free hosting may delay scheduled work.
- GET /runtime exposes the public profile, source revision and configured limits. GET /auth/client-identity is owner-scoped and returns a fingerprint/source for provider spoof verification, without publishing the client address.
