FROM docker.io/library/python:3.12-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && (test -x /usr/bin/python3 || ln -s /usr/local/bin/python3 /usr/bin/python3)
WORKDIR /app
COPY services/upstream_sync/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --only-binary=:all: -r /tmp/requirements.lock \
 && pip check
COPY services/ /app/services/
COPY entrypoint.sh /usr/local/bin/repository-services-entrypoint
RUN chmod 755 /usr/local/bin/repository-services-entrypoint /app/services/repository_import/askpass.py
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SYNC_CONFIG=/run/config/config.json
USER 1000:1000
ENTRYPOINT ["/usr/local/bin/repository-services-entrypoint"]
CMD ["gunicorn", "--bind", "unix:/run/sync/api.sock", "--umask", "7", "--workers", "2", "--threads", "2", "services.upstream_sync.api:application()"]
