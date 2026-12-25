# ModelForge AI project status

## Completion and security update · December 25, 2026

GitHub [verification](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51826954680) and [security checks](https://github.com/Aditya-garg02/ModelForge-AI/actions/runs/51826954775) passed for the first release in this pass, `0a593b6`. Vercel and Render deployed that revision. The hosted migration retained a pre-existing test session and inference key, identical dataset and fitted artifact bytes, and the expected prediction. Live browser checks passed for training controls and mobile Learning Lab. Follow-up verification covers a JSON timestamp export fix and GitHub's repository-specific immutable workflow identity.

- Live app: https://modelforge-ai-eight.vercel.app
- Public MIT repository: https://github.com/Aditya-garg02/ModelForge-AI
- API: https://modelforge-api-ljqd.onrender.com/api
- Hosting: Vercel Hobby, Render Free in My Workspace, Neon Free PostgreSQL 17 in Singapore. No paid resource or billing change was made.

## Completed in this pass

- Removed ReportLab/Pillow and optional LightGBM from the supported runtime. PDF reports use a tested vector/text writer. Legacy LightGBM serving is explicitly disabled until an upstream fix; its historical records remain readable.
- Replaced the affected Debian runtime with a digest-pinned Wolfi base, upgraded installed packaging tools, used the patched PostgreSQL 18 backup client, and removed pip from final runtimes. Advisory thresholds remain enabled without ignore rules.
- Added actor-scoped workspace memberships, one-use email-bound invitation codes, editor/reviewer roles, workspace switching, revocation of member sessions/keys, and independent approval bound to an exact model version and binary serving threshold. Self-approval is denied.
- Added separate-partition sigmoid calibration, soft-voting/averaging ensembles, shared-split feature-selector comparisons, held-out bootstrap intervals, Brier/log-loss and reliability bins. Optional UMAP has a fitted out-of-sample transform and loads only when used.
- Added scheduled drift, latency and error notifications in the workspace inbox, duplicate-alert suppression, delivery history, acknowledgement and bounded retention. Due work resumes after free-service sleep.
- Added model cards, a real API playground, configurable binary serving thresholds, expanded PDF/HTML/JSON diagnostics and optional Full-profile SHAP exports.
- Added hard process isolation for Portfolio training, safe proxy-header defaults, global authentication/prediction/storage budgets, bounded prediction history, security response headers and storage-budget warnings.
- Added seventeen Learning Lab topics with equations, complexity and worked examples; all five interactive demonstrations are exercised. Added a DVC pipeline/lock for the attributed public Iris example, with no credentials or remote configured.
- Added six-hour GitHub OIDC maintenance without a database password in GitHub, streaming age-encrypted PostgreSQL backup support, a private Neon bucket, and restoration into a new isolated database.

## Verification

The current local application suite passed 89 Python tests (one optional UMAP test skipped in the base environment), Ruff, frontend lint/typecheck, three frontend tests, production build and ten Playwright tests. The Linux Full ML suite passed 60 tests including actual UMAP, supported estimators, metric/search combinations and artifact contracts. Both SQLite and PostgreSQL migrations passed drift checks. Real Celery/MLflow, byte-identical artifacts and restart persistence passed. Plain and encrypted backup restoration passed. Final evidence and any reruns appear in TEST_REPORT.md.

All four Python locks and the npm lock passed advisory audits. Scans of Portfolio, Full, tracking, frontend, PostgreSQL and Redis reported zero high or critical findings. No advisory was suppressed. The isolated 0.1 CPU and 512 MiB test completed training, prediction and cancellation with a peak of 445 MiB. A separate hard-timeout test confirmed that Celery replaced the stopped child and persisted a subsequent training run.

## Remaining external constraints

1. Cloud backup activation needs explicit permission to save the newly created storage access credentials in Render. Automatic approval review rejected this transfer because the earlier consent covered only database credentials. The encrypted backup code and independent local recovery test are complete. The private recovery key is ignored by Git at data/recovery/modelforge-backup.key; keep a separate secure copy.
2. The free public service runs Portfolio. Redis/Celery/MLflow, UMAP and SHAP are available in the locally verified Full profile. No paid background worker was provisioned.
3. Free hosting has cold starts, bounded CPU/RAM/storage and no production uptime SLA. Monitoring resumes on wake and six-hour maintenance is best effort. A larger public workload, 24/7 response ownership and formal screen-reader/user testing require ongoing operations.
4. LightGBM remains disabled pending a fixed upstream release. All shipped enabled dependencies are still subject to future advisories.

The original publication/initial hosted acceptance history is preserved in TEST_REPORT.md and Git history. See FINAL_COMPLETION_AUDIT.md, SECURITY_REVIEW.md and REQUIREMENTS_AUDIT.md for the current scope.
