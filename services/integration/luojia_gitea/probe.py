"""Explicit, fixture-scoped AC-API probe. No secrets or raw responses in evidence."""
import argparse
import hashlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys

from .client import Client, GiteaError, repository_segment, segment, validate_base

ROOT = Path(__file__).resolve().parents[3]
ENV_NAME = re.compile(r'C02_[A-Z0-9_]+_TOKEN')


def _require(condition, code='INVALID_MANIFEST'):
    if not condition: raise GiteaError(code)


def load_manifest(path):
    try:
        manifest = json.loads(Path(path).read_text())
        required = {'fixture_label', 'api_base', 'expected_version', 'b02_source_commit',
                    'confirmed_test_instance', 'allow_http_loopback', 'owner', 'repository',
                    'private_owner', 'private_repository', 'target_sha', 'tag_prefix',
                    'expected_repository_ids', 'expected_pull_ids', 'tokens'}
        _require(isinstance(manifest, dict) and set(manifest) == required)
        _require(manifest['confirmed_test_instance'] is True)
        _require(type(manifest['allow_http_loopback']) is bool)
        validate_base(manifest['api_base'], manifest['allow_http_loopback'])
        _require(re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', manifest['fixture_label']))
        _require(re.fullmatch(r'[0-9a-f]{40}', manifest['b02_source_commit']))
        _require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', manifest['target_sha']))
        _require(re.fullmatch(r'[0-9A-Za-z][0-9A-Za-z.+_-]{0,63}', manifest['expected_version']))
        for key in ['owner', 'private_owner']:
            segment(manifest[key])
        for key in ['repository', 'private_repository']:
            repository_segment(manifest[key])
        _require(re.fullmatch(r'c02-[a-z0-9-]{1,40}', manifest['tag_prefix']))
        for key in ['expected_repository_ids', 'expected_pull_ids']:
            v = manifest[key]
            _require(type(v) is list and len(v) >= 2 and len(set(v)) == len(v)
                     and all(type(i) is int and i > 0 for i in v))
        tokens = manifest['tokens']
        _require(set(tokens) == {'reader', 'writer', 'outsider', 'revocable'})
        _require(len(set(tokens.values())) == 4 and all(ENV_NAME.fullmatch(v) for v in tokens.values()))
        return manifest
    except GiteaError:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise GiteaError('INVALID_MANIFEST') from None


def check_b02(manifest, root=ROOT):
    try:
        handoff = json.loads((root/'docs/planning/ai-handoffs/T-B02/handoff.json').read_text())
        _require(handoff['task_id'] == 'T-B02' and handoff['source_commit'] == manifest['b02_source_commit']
                 and handoff['readiness']['integration_ready'] is True, 'B02_NOT_READY')
        # Ready for integration does not assert B02's final acceptance.
    except (OSError, ValueError, KeyError, TypeError):
        raise GiteaError('B02_NOT_READY') from None


def environment_token(name):
    def read():
        token = os.environ.get(name)
        if not token: raise GiteaError('CREDENTIAL_NOT_CONFIGURED')
        return token
    return read


def run_probe(manifest, phase, *, allow_test_write=False, baseline=None,
              make_client=None, source_commit=None, ca_file=None):
    """make_client enables reviewed in-memory protocol doubles, never real evidence."""
    response_statuses = []
    is_double = make_client is not None
    if make_client is None:
        def make_client(role):
            provider = (lambda: None) if role == 'anonymous' else environment_token(manifest['tokens'][role])
            return Client(manifest['api_base'], provider,
                          ca_file=ca_file,
                          allow_http_loopback=manifest['allow_http_loopback'])
    original_factory = make_client
    def observed_client(role):
        client = original_factory(role)
        original_transport = client._transport
        def observed_transport(*args):
            response = original_transport(*args)
            response_statuses.append(response.status)
            return response
        client._transport = observed_transport
        return client
    make_client = observed_client
    report = {'task_id': 'T-C02', 'acceptance_id': 'AC-API', 'phase': phase,
              'kind': 'protocol_double' if is_double else 'real_integration', 'fixture_label': manifest['fixture_label'],
              'instance_digest': hashlib.sha256(manifest['api_base'].encode()).hexdigest(),
              'b02_source_commit': manifest['b02_source_commit'], 'source_commit': source_commit,
              'expected_version': manifest['expected_version'], 'actual_version': None,
              'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'result': 'FAIL', 'cases': []}

    def case(label, action, accepts=lambda value: True, expected_status=None):
        start = len(response_statuses)
        try:
            value = action()
            ok = expected_status is None and accepts(value)
            item = {'case': label, 'result': 'PASS' if ok else 'FAIL', 'code': 'RESPONSE_RECEIVED'}
        except GiteaError as exc:
            ok = expected_status is not None and exc.status in expected_status
            item = {'case': label, 'result': 'PASS' if ok else 'FAIL',
                    'code': exc.code, 'http_status': exc.status}
        item['http_statuses'] = response_statuses[start:]
        report['cases'].append(item)
        return item['result'] == 'PASS'

    if phase == 'revoked':
        _require(isinstance(baseline, dict) and baseline.get('kind') == report['kind']
                 and baseline.get('phase') == 'baseline' and baseline.get('result') == 'PASS'
                 and baseline.get('fixture_label') == manifest['fixture_label']
                 and baseline.get('b02_source_commit') == manifest['b02_source_commit']
                 and baseline.get('instance_digest') == report['instance_digest']
                 and any(x.get('case') == 'revocable_before' and x.get('result') == 'PASS'
                         for x in baseline.get('cases', [])), 'BASELINE_REQUIRED')
        _require(baseline['checked_at_utc'] < report['checked_at_utc'], 'BASELINE_REQUIRED')
        # No revoke/admin API here: owner revokes only the disposable test credential.
        client = make_client('revocable')
        case('revoked_after', lambda: client.get('/user'), expected_status={401})
    else:
        _require(phase == 'baseline' and allow_test_write is True, 'TEST_WRITE_NOT_AUTHORIZED')
        reader, writer = make_client('reader'), make_client('writer')
        version = reader.get('/version')
        _require(isinstance(version, dict) and version.get('version') == manifest['expected_version'], 'VERSION_MISMATCH')
        report['actual_version'] = manifest['expected_version']
        identity = reader.get('/user')
        _require(isinstance(identity, dict) and type(identity.get('id')) is int and identity['id'] > 0, 'INVALID_IDENTITY')
        report['preflight_http_statuses'] = response_statuses[:]
        case('reader_identity', lambda: identity)
        case('writer_same_principal', lambda: writer.get('/user'),
             lambda v: isinstance(v, dict) and v.get('id') == identity['id'])
        case('reader_repository', lambda: reader.repository(manifest['owner'], manifest['repository']), lambda v: type(v) is dict and v.get('id') in manifest['expected_repository_ids'])
        case('repositories_all_pages', lambda: reader.repositories(limit=1),
             lambda v: {x['id'] for x in v} == set(manifest['expected_repository_ids']))
        case('pulls_all_pages', lambda: reader.pulls(manifest['owner'], manifest['repository'], limit=1),
             lambda v: {x['id'] for x in v} == set(manifest['expected_pull_ids']))
        # Only attempt denied write when the same credential has proved read access.
        read_ready = all(x['result'] == 'PASS' for x in report['cases'])
        if read_ready:
            case('reader_write_denied', lambda: reader.create_test_tag(manifest['owner'], manifest['repository'],
                 manifest['tag_prefix']+'-read-denied', manifest['target_sha']), expected_status={403})
            case('writer_write_allowed', lambda: writer.create_test_tag(manifest['owner'], manifest['repository'],
                 manifest['tag_prefix']+'-writer', manifest['target_sha']),
                 lambda v: isinstance(v, dict) and v.get('name') == manifest['tag_prefix']+'-writer'
                 and isinstance(v.get('commit'), dict) and v['commit'].get('sha') == manifest['target_sha'])
        else:
            report['cases'].append({'case': 'scope_write_probes', 'result': 'NOT_RUN', 'code': 'READ_BASELINE_FAILED'})
        private_exists = case('private_visibility_control', lambda: writer.repository(
            manifest['private_owner'], manifest['private_repository']),
            lambda v: isinstance(v, dict) and type(v.get('id')) is int and v['id'] > 0 and v.get('private') is True)
        if private_exists:
            for role in ['outsider', 'anonymous']:
                case(role+'_private_hidden', lambda role=role: make_client(role).repository(
                     manifest['private_owner'], manifest['private_repository']), expected_status={404})
        else:
            report['cases'].append({'case': 'private_denial_probes', 'result': 'NOT_RUN', 'code': 'PRIVATE_CONTROL_FAILED'})
        case('revocable_before', lambda: make_client('revocable').get('/user'),
             lambda v: isinstance(v, dict) and type(v.get('id')) is int and v['id'] > 0)
    report['result'] = 'PASS' if report['cases'] and all(x['result'] == 'PASS' for x in report['cases']) else 'FAIL'
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='C02 approved B02 fixture probe; outputs metadata only')
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--phase', choices=['baseline', 'revoked'], required=True)
    parser.add_argument('--baseline-report')
    parser.add_argument('--allow-test-write', action='store_true')
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--ca-file', help='Approved public CA; certificate and hostname verification stay enabled')
    args = parser.parse_args(argv)
    report = {'task_id': 'T-C02', 'kind': 'real_integration', 'result': 'BLOCKED', 'cases': []}
    try:
        _require(re.fullmatch(r'[0-9a-f]{40}', args.source_commit))
        manifest = load_manifest(args.manifest)
        check_b02(manifest)
        baseline = json.loads(Path(args.baseline_report).read_text()) if args.baseline_report else None
        report.update(result='FAIL', phase=args.phase, source_commit=args.source_commit,
                      fixture_label=manifest['fixture_label'], b02_source_commit=manifest['b02_source_commit'])
        report = run_probe(manifest, args.phase, allow_test_write=args.allow_test_write,
                           baseline=baseline, source_commit=args.source_commit, ca_file=args.ca_file)
    except GiteaError as exc:
        report['code'] = exc.code
        if exc.status is not None: report['http_status'] = exc.status
    except (OSError, ValueError, TypeError, KeyError):
        report['code'] = 'INVALID_LOCAL_INPUT'
    try:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    except OSError:
        print('REPORT_WRITE_FAILED', file=sys.stderr)
        return 2
    print(report['result'])
    return 0 if report['result'] == 'PASS' else 2 if report['result'] == 'BLOCKED' else 1


if __name__ == '__main__':
    sys.exit(main())
