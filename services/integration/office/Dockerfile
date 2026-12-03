ARG PYTHON_BASE=python:3.12-slim-bookworm
FROM ${PYTHON_BASE}

USER root
WORKDIR /srv/luojia
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/luojia/services/integration/office:/srv/luojia/services/integration

COPY services/integration/c03/requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock \
    && rm /tmp/requirements.lock

COPY services/integration/luojia_gitea services/integration/luojia_gitea
COPY services/integration/office/office services/integration/office/office
COPY services/integration/office/deploy/container_entrypoint.py /usr/local/bin/luojia-office-entrypoint
RUN chmod 0555 /usr/local/bin/luojia-office-entrypoint

ENTRYPOINT ["python", "/usr/local/bin/luojia-office-entrypoint"]
