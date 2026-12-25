# Contributing

Use Python 3.12 and Node 24. Follow README setup and keep private samples under ignored data/. Describe a reproducible user need before changing behavior.

Preserve ownership scoping and keep preprocessing, training-only sampling and estimators inside a single fitted pipeline. Never add model-upload deserialization. Add a migration for schema changes and verify upgrade and drift checks against a disposable database.

Before submitting, run python -m pytest and python -m ruff check . from the root. From frontend run npm run lint, npm run typecheck, npm test, npm run build and npm run test:e2e. Include relevant evidence and actual limitations in the pull request.

Review staged files for credentials and private data. Follow SECURITY.md for vulnerability reports.
