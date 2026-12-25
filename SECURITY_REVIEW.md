# ModelForge AI security review

Reviewed in the December 25, 2026 completion pass. Scope: repository, exact dependency locks, local isolated Portfolio/Full stacks, browser workflows and the existing authorized free deployment. This is bounded engineering verification, not a production security certification.

## Resolved release findings

- ReportLab and Pillow were removed from all runtime locks. Reports do not parse images; the replacement PDF writer is independently parsed with pypdf and tested for pagination and literal escaping. Pillow's unpatched ImageMath advisory is therefore absent from shipped runtimes.
- LightGBM is absent from the Full lock and catalog and explicitly refused for historical serving. Upstream CVE-2026-92786 remains unresolved through 4.7.0; supported boosting/voting alternatives remain enabled.
- Runtime images use a digest-pinned Wolfi base with patched OS libraries. PostgreSQL client 18 is used for backups because the available 17 client was affected. Archive restoration against PostgreSQL 17 is exercised.
- Final images run the application as UID 65532. Dependency checks run during builds; pip is removed afterward because installation is not a production function. This also removes pip's stale embedded setuptools 70.3.0 SBOM, a reported scanner false positive. Installed setuptools is 84.2.1. No CVE is ignored and no scan threshold was lowered.
- Four Python lock audits and npm audit are clean. Portfolio, Full/worker, tracking, frontend, PostgreSQL and Redis retain high/critical scan gates in GitHub.

Sources: [Pillow advisory](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9), [LightGBM advisory](https://www.cve.org/CVERecord?id=CVE-2026-92786), [upstream pip SBOM issue](https://github.com/aquasecurity/trivy/discussions/11259).

## Enforced application boundaries

- Every private resource is selected using the authenticated workspace. Public reference data is explicitly read-only. Invitation codes are random, hashed, email-bound, expiring and single use. Roles are checked against current membership on each session request.
- Owners control membership/policy, editors mutate workspace resources, reviewers inspect and decide reviews. Independent promotion cannot be self-approved and applies only to the reviewed version/threshold. Revocation deletes that actor's workspace sessions and API keys.
- Argon2 protects passwords; random session/API tokens are stored as hashes and expire. Account erasure reauthenticates, refuses active jobs and removes owned data transactionally. Logs and validation responses avoid request values and credentials.
- The API accepts bounded CSV/XLSX/JSON tables. It never accepts uploaded serialized models. joblib loading is restricted to platform-fitted artifacts retrieved after workspace authorization.
- Transformations, selectors, optional sampling and estimators are fitted as one pipeline within each training fold. Calibration rows are separated before model selection and test rows remain held out.
- Atomic database quotas cover sessions, authentication, jobs, predictions and storage. Portfolio training runs in a disposable process with cancellation and a wall-clock ceiling. Full Celery also has hard limits and an interrupted-job watchdog.
- Proxy forwarding is disabled at the ASGI server. Arbitrary X-Forwarded-For is ignored. An optional edge header is accepted only from an explicitly configured private ingress network. Default socket identity is conservative; provider-specific trust requires hosted spoof checks.
- Exact HTTPS CORS, TLS PostgreSQL, body/schema limits, security headers and no-store private responses remain enforced. Compose database/broker traffic stays internal; UI/tracking ports bind to loopback.

## Maintenance and recovery

Scheduled in-app drift/latency/error alerts are scoped to the workspace; unchanged alerts are deduplicated. Notifications and telemetry have bounded retention. No external email or chat messages are automatically sent by the app.

The maintenance endpoint accepts only RS256 GitHub OIDC identities for owner ID 261755119 and repository ID 1511157104, main, the exact maintenance workflow, the expected audience/issuer and scheduled/manual events. It checks the [immutable subject](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims) against the repository configuration, verifies expiry and signature, and limits token replay. Forks, pull requests, other workflows and arbitrary session tokens do not receive operator access.

Backups stream from pg_dump directly into age; plaintext is never written to disk. Encryption uses only a public recipient in the service, with the recovery identity kept locally. Private S3 storage uses path-style SigV4 and server-owned keys. Backup size/time/retention are bounded to 32 MiB, 90 seconds and seven daily objects. Restore tooling creates a fresh database and never overwrites production.

With explicit owner authorization, the unused backup credential was revoked. Its replacement is restricted to storage read and write on the application branch. Only the S3 access pair was transferred to protected Render settings. The separate API token and private decryption identity were excluded. The bucket is private. The first encrypted object was restored into a temporary network-isolated PostgreSQL 17 instance, then the in-memory database was discarded. Rotate the credential before it expires and keep a secure independent copy of the recovery identity.

## Limits

Free providers do not provide a production availability or capacity guarantee. Full optional workloads remain local rather than buying workers. Long-running soak tests, formal assistive-technology testing and an organizational incident-response/privacy process remain operational work. Package and provider checks must be rerun as advisories and services change.
