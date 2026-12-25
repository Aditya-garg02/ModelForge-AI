FROM ghcr.io/mlflow/mlflow:v3.18.0
USER root
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --upgrade \
        'setuptools==84.2.1' 'jaraco.context==6.1.0' 'wheel==0.46.2'
