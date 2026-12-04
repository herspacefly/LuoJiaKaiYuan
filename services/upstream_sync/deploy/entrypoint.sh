#!/bin/sh
set -eu
umask 077
# Public CA certificate only; PATs never enter this shell or its argv.
cat /etc/ssl/certs/ca-certificates.crt /run/config/platform-ca.crt > /tmp/luojia-ca.pem
exec "$@"
