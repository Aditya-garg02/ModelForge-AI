FROM python:3.12-slim AS demo
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY backend/requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir -r /tmp/requirements.lock \
    && useradd --create-home --uid 10001 modelforge \
    && mkdir /app/data \
    && chown modelforge:modelforge /app/data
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
USER modelforge
EXPOSE 8000
CMD ["sh", "/app/start-backend.sh"]

FROM demo AS full
USER root
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements-full.lock /tmp/requirements-full.lock
RUN python -m pip install --no-cache-dir -r /tmp/requirements-full.lock
USER modelforge

FROM demo AS portfolio
