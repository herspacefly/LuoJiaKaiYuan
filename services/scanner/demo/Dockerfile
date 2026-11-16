ARG BASE_IMAGE
FROM ${BASE_IMAGE}
USER root
COPY wheels /wheels
COPY requirements.lock /tmp/requirements.lock
RUN python3 -m venv /opt/tools && /opt/tools/bin/python -m pip install --no-index --find-links=/wheels --require-hashes --no-compile -r /tmp/requirements.lock && rm -r /wheels /tmp/requirements.lock
COPY luojia_scanner /opt/luojia/luojia_scanner
COPY worker.py d08_isolation.py installed_manifest.py manifest.json /opt/luojia/
COPY packets /input
RUN python3 /opt/luojia/installed_manifest.py /opt/tools && find /opt/luojia /input /opt/tools -type d -exec chmod 0555 {} + && find /opt/luojia /input -type f -exec chmod 0444 {} +
USER 65532:65532
WORKDIR /job
ENTRYPOINT ["python3", "-I", "/opt/luojia/worker.py"]
