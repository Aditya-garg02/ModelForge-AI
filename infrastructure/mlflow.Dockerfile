FROM cgr.dev/chainguard/wolfi-base@sha256:0832f44406b8c9adac5783a829e2cae1daa7a7f32f56e61135f13151995385fc
RUN apk upgrade --no-cache && apk add --no-cache python-3.12-base python-3.12 py3.12-pip libstdc++ libgomp su-exec \
    && python3.12 -m venv /opt/venv \
    && /opt/venv/bin/python -m pip install --no-cache-dir setuptools==84.2.1 wheel==0.48.0 \
    && apk del py3.12-pip python-3.12 py3-pip-wheel
ENV PATH=/opt/venv/bin:$PATH HOME=/tracking
COPY backend/requirements-tracking.lock /tmp/requirements-tracking.lock
RUN python -m pip install --no-cache-dir -r /tmp/requirements-tracking.lock \
    && python -m pip check && python -m pip uninstall -y pip
COPY infrastructure/tracking-entrypoint.sh /tracking-entrypoint.sh
ENTRYPOINT ["sh", "/tracking-entrypoint.sh"]
