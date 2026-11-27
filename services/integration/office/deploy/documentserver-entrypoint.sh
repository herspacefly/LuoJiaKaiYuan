#!/bin/bash
set -euo pipefail
umask 077

if [[ -z "${OFFICE_DOCUMENT_JWT_SECRET_FILE:-}" || ! -f "${OFFICE_DOCUMENT_JWT_SECRET_FILE}" ]]; then
    echo "missing Document Server JWT secret file" >&2
    exit 1
fi
export JWT_ENABLED=true
export JWT_SECRET
JWT_SECRET="$(tr -d '\r\n' < "${OFFICE_DOCUMENT_JWT_SECRET_FILE}")"
export JWT_HEADER=Authorization
export JWT_IN_BODY=true

if [[ -f /usr/local/share/ca-certificates/luojia-root.crt ]]; then
    update-ca-certificates >/dev/null
fi
exec /app/ds/run-document-server.sh
