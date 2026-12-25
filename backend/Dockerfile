FROM cgr.dev/chainguard/wolfi-base@sha256:0832f44406b8c9adac5783a829e2cae1daa7a7f32f56e61135f13151995385fc AS demo
RUN apk upgrade --no-cache && apk add --no-cache python-3.12-base python-3.12 py3.12-pip libstdc++ libgomp postgresql-18-client age \
    && python3.12 -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --no-cache-dir setuptools==84.2.1 wheel==0.48.0 \
    && apk del py3.12-pip python-3.12 py3-pip-wheel
ENV PATH=/opt/venv/bin:$PATH
ENV HOME=/app/data NUMBA_CACHE_DIR=/app/data/numba-cache XDG_CACHE_HOME=/app/data/.cache
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY backend/requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir -r /tmp/requirements.lock \
    && mkdir /app/data \
    && chown 65532:65532 /app/data
COPY alembic.ini .
COPY backend backend
COPY ml_engine ml_engine
COPY mlops mlops
COPY datasets datasets
COPY infrastructure/start-backend.sh /app/start-backend.sh
RUN mkdir /app/seed \
    && export MF_DATABASE_URL=sqlite:////app/seed/demo.db \
    && python -m alembic upgrade head \
    && python -m backend.app.demo_bundle
ENV MF_DEMO_BUNDLE=/app/seed/demo.db
USER 65532:65532
EXPOSE 8000
CMD ["sh", "/app/start-backend.sh"]

FROM demo AS full
USER root
COPY backend/requirements-full.lock /tmp/requirements-full.lock
RUN python -m pip install --no-cache-dir -r /tmp/requirements-full.lock \
    && python -m pip check && python -m pip uninstall -y pip
USER 65532:65532

FROM demo AS portfolio
USER root
RUN python -m pip check && python -m pip uninstall -y pip
USER 65532:65532
