"""Fresh fixed-input staging or moderation checks on the admitted demo server.

Run each suite serially from a separate /tmp/luojia-c08-native-* clean checkout.
The upstream verifiers retain their original guards, limits and finalizers.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from bootstrap import ROOT


def gate_suite(*, refuse_unknown=False):
    import staging_control as staging

    class D09Suite(staging.StagingSuite):
        def prepare(self, *, expect_unknown):
            # The historical C08 unknown case writes Git before failing metadata
            # confirmation. D09's required case rejects an unknown check BEFORE
            # any final ref update; do not revoke the metadata marker here.
            adapter = super().prepare(expect_unknown=False if refuse_unknown else expect_unknown)
            if refuse_unknown:
                self.ledger.finalize = self.finalize_refusal
            return adapter

        def finalize_refusal(self, adapter, *, expect_merge, expect_unknown=False):
            from prewrite_unknown import verify_prewrite_unknown
            staging.require(expect_merge and expect_unknown, 'Approved native reports required before invalidation')
            self.ledger.app.config['C08_ATOMIC_ADAPTER'] = adapter
            with self.ledger.app.app_context():
                staging.require(self.ledger.service.evaluate(self.ledger.candidate_id)['merge_ready'],
                                'Four native checks and current approval must initially pass')
            self.prewrite_refusal = verify_prewrite_unknown(self)
            return {'issue_result': 'EXPECTED_REJECTION', 'permits_issued': 2, 'merge': self.prewrite_refusal}

        def finish(self, approval, *, expect_unknown):
            if not refuse_unknown:
                return super().finish(approval, expect_unknown=expect_unknown)
            f = self.fixture
            sealed = f.verify_seal()
            staging.require(not list(self.repo.rglob('*.lock'))
                            and approval['merge'] == self.prewrite_refusal
                            and self.refs() == self.prewrite_refusal['refs_before']
                            and self.pull() == self.prewrite_refusal['pull_before'],
                            'Unknown checks changed the formal refs or PR')
            return {'result': 'PASS', 'scope': 'fixed-candidate-staging-only',
                    'case': 'unknown-and-incomplete-before-ref-write',
                    'prewrite_refusal_verified': True, 'target_unchanged': True,
                    'gitea_image': f.image, 'gitea_image_id': sealed['Image'],
                    'gateway_image': f.caddy_image, 'gateway_digest': f.gateway_digest,
                    'gitea_configuration_digest': f.config_digest,
                    'checks': len(f.staging_records), 'independent_human_review': 'NOT_RUN'}

        def permit_negatives(self):
            super().permit_negatives()
            before, pull = self.refs(), self.pull()
            base = '/api/v1' + self.fixture.base
            for actor in ('writer', 'site-admin'):
                for context in ('luojia/security', 'luojia/ci'):
                    response = self.public('POST', base + '/statuses/' + self.candidate['head_sha'],
                        self.roles[actor], {'context': context, 'state': 'success',
                                           'description': 'D09 inert same-name state probe'})
                    staging.require(response.status_code == 403 and response.content == staging.MARKER,
                                    'D09 same-name status escaped the actual public ingress')
                    staging.require(self.refs() == before and self.pull() == pull,
                                    'D09 fake status changed ref or PR')
                    self.record('D09', 'same-name-' + context, actor=actor, before=before,
                                http_status=403, rejection=staging.MARKER.decode())
            for label, path, body in (
                ('delete-workflow', base + '/contents/.gitea/workflows/success.yml',
                 {'branch': 'pr-success', 'sha': self.candidate['head_sha']}),
                ('weaken-rules', base + '/contents/.gitleaks.toml', {'content': 'aW5lcnQK'}),
            ):
                response = self.public('DELETE' if label == 'delete-workflow' else 'PUT', path,
                                       self.roles['writer'], body)
                staging.require(response.status_code == 403 and response.content == staging.MARKER,
                                'D09 configuration mutation escaped gateway')
                staging.require(self.refs() == before and self.pull() == pull,
                                'D09 configuration probe changed ref or PR')
                self.record('D09', label, actor='writer', before=before, http_status=403,
                            rejection=staging.MARKER.decode())

    return staging.StagingFixture, D09Suite


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true', required=True)
    parser.add_argument('--suite', choices=('gate-confirmed', 'gate-unknown', 'moderation'), required=True)
    parser.add_argument('--official', type=Path)
    parser.add_argument('--official-pins', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if (os.getuid() != 0 or ROOT.parent != Path('/tmp') or not ROOT.name.startswith('luojia-c08-native-')
            or args.report.exists() or args.report.is_symlink()):
        parser.error('Fresh private root checkout and new report required')
    relevant = ['services/integration', 'infra', 'tests/integration/security_bypass', 'tests/fixtures/security_bypass']
    if subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', *relevant], cwd=ROOT).returncode:
        parser.error('Relevant source differs from the recorded commit')
    if args.suite.startswith('gate-') and (args.official is None or args.official_pins is None):
        parser.error('Pre-registered official snapshots and pins required')
    if args.suite.startswith('gate-'):
        disk = os.statvfs('/var/lib/luojia-b04')
        if disk.f_bavail * disk.f_frsize < 256 * 1024**2:
            parser.error('Dedicated execution disk has less than 256 MiB free; no job started')
    # This check observes existing activity, never stops another member's job.
    for file in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            argv = file.read_bytes().split(b'\0')
        except (FileNotFoundError, PermissionError):
            continue
        scripts = [Path(os.fsdecode(v)).name for v in argv if v.endswith(b'.py')]
        if file.parent.name != str(os.getpid()) and any(s in (
                'verify_platform_control.py', 'verify_native_candidate.py', 'verify_real.py',
                'run_real.py', 'real_suite.py') for s in scripts):
            parser.error('Another real verifier is active; run serially')
    stamp = datetime.now(timezone.utc).isoformat()
    if args.suite == 'moderation':
        # Load by an explicit name: c04 and c09 both contain verify_real.py.
        import importlib.util
        spec = importlib.util.spec_from_file_location('d09_c09_real', ROOT / 'services/integration/c09/verify_real.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.verify()
        with args.report.open('x') as stream:
            json.dump(result, stream, indent=2)
            stream.write('\n')
    else:
        import verify_native_candidate as native
        fixture, suite = gate_suite(refuse_unknown=args.suite == 'gate-unknown')
        if any((component / '.local').exists() for component in (native.DEMO, native.D08)):
            parser.error('Fresh scanner contexts required')
        result = native.verify(args.official, args.official_pins, args.report,
            fixture_factory=fixture, platform_suite=suite, expect_unknown=args.suite == 'gate-unknown')
    receipt = {'task_id': 'T-D09', 'kind': 'real_integration', 'suite': args.suite,
        'started_at': stamp, 'finished_at': datetime.now(timezone.utc).isoformat(),
        'command': [sys.executable, *sys.argv],
        'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'report_sha256': hashlib.sha256(args.report.read_bytes()).hexdigest(), 'result': result['result'],
        'scope': 'fixed-reviewed-single-server-disposable-only', 'independent_review': 'NOT_RUN'}
    with args.report.with_suffix('.invocation.json').open('x') as stream:
        json.dump(receipt, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'suite': args.suite, 'result': result['result']}))
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
