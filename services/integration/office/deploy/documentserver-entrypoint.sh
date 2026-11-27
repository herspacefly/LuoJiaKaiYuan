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

document_ca=/usr/local/share/ca-certificates/luojia-root.crt
if [[ ! -f "${document_ca}" ]]; then
    echo "missing Document Server outbound CA" >&2
    exit 1
fi
export NODE_EXTRA_CA_CERTS="${document_ca}"
export NODE_OPTIONS=--use-openssl-ca
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
update-ca-certificates >/dev/null
exec /app/ds/run-document-server.sh
