"""Static deployment checks for the Office/Document Server trust boundary."""
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OVERRIDE = ROOT / 'infra/platform/office-test.override.yaml'
ENTRYPOINT = ROOT / 'services/integration/office/deploy/documentserver-entrypoint.sh'
CA_PATH = '/usr/local/share/ca-certificates/luojia-root.crt'


class OfficeDeployTests(unittest.TestCase):
    def test_documentserver_node_receives_the_mounted_outbound_ca(self):
        override = OVERRIDE.read_text()
        self.assertIn(f'NODE_EXTRA_CA_CERTS: {CA_PATH}', override)
        self.assertIn('NODE_OPTIONS: --use-openssl-ca', override)
        self.assertIn('SSL_CERT_FILE: /etc/ssl/certs/ca-certificates.crt', override)
        self.assertIn(f'./.local/ca.crt:{CA_PATH}:ro', override)

    def test_documentserver_uses_only_the_internal_capability_proxy(self):
        override = OVERRIDE.read_text()
        caddy = (ROOT / 'infra/platform/Caddyfile').read_text()
        self.assertIn('OFFICE_DOCUMENT_STORAGE_ORIGIN: http://caddy:8081', override)
        self.assertIn('http://:8081', caddy)
        self.assertIn('/platform/api/v1/office/file/*', caddy)
        self.assertIn('/platform/api/v1/office/callback/*', caddy)
        self.assertIn('respond 404', caddy)

    def test_entrypoint_fails_closed_and_exports_ca_before_start(self):
        entrypoint = ENTRYPOINT.read_text()
        self.assertIn('missing Document Server outbound CA', entrypoint)
        export = entrypoint.index('export NODE_EXTRA_CA_CERTS=')
        self.assertIn('export NODE_OPTIONS=--use-openssl-ca', entrypoint)
        self.assertIn('export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt', entrypoint)
        update = entrypoint.index('update-ca-certificates')
        start = entrypoint.index('exec /app/ds/run-document-server.sh')
        self.assertLess(export, update)
        self.assertLess(update, start)


if __name__ == '__main__':
    unittest.main()
