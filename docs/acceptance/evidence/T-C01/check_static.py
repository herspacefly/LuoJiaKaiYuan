#!/usr/bin/env python3
"""Offline W1 contract checks. Never runs a service, repository code or a network request."""
import argparse
import copy
import datetime as dt
import hashlib
import hmac
import importlib.metadata
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / 'docs/contracts/v1-draft'
EVIDENCE = ROOT / 'docs/acceptance/evidence/T-C01'
HANDOFF = ROOT / 'docs/planning/ai-handoffs/T-C01'
VERSION = 'c01-contract-v1-draft.1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key: ' + key)
        result[key] = value
    return result


def parse(text):
    return json.loads(text, object_pairs_hook=no_duplicates,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def read(path):
    return parse(path.read_text(encoding='utf-8'))


FORMAT = FormatChecker()


@FORMAT.checks('date-time', raises=(ValueError, TypeError))
def strict_utc(value):
    if not isinstance(value, str):
        return True  # type is checked independently by Schema
    if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', value):
        return False
    dt.datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    return True


def time(value):
    require(strict_utc(value), 'invalid strict UTC')
    return dt.datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)


def semantic(name, value):
    """Only fixture relationships; this is not an authorization or production gate."""
    if name == 'Report':
        generated, expires, retain = map(time, [value['generated_at'], value['expires_at'], value['retain_until']])
        require(generated < expires <= generated + dt.timedelta(hours=24), 'report TTL')
        require(expires <= retain <= generated + dt.timedelta(days=30), 'retention')
        require({x['kind'] for x in value['intelligence']} == {'vulnerability', 'malicious_package'}, 'two intelligence kinds')
        for intel in value['intelligence']:
            updated = time(intel['updated_at'])
            require(updated <= generated, 'future intelligence')
            if intel['status'] == 'fresh':
                require(generated - updated < dt.timedelta(hours=48), 'stale intelligence labelled fresh')
    if name == 'Task':
        created, deadline = map(time, [value['created_at'], value['deadline_at']])
        require(created < deadline <= created + dt.timedelta(seconds=600), 'task deadline')
        if value['lease']:
            require(value['lease']['task_id'] == value['id'], 'task/lease identity')
            require(value['lease']['attempt'] == value['attempt'], 'task/lease attempt')
            require(created < time(value['lease']['expires_at']) <= deadline, 'lease outside task deadline')
    if name == 'ResultRequest':
        report, lease = value['report'], value['lease']
        semantic('Report', report)
        require(report['task_id'] == lease['task_id'], 'result/lease task mismatch')
        require(time(report['generated_at']) < time(lease['expires_at']), 'result at/after lease expiry')
    if name in ['NormalizedEvent', 'GiteaPush']:
        require((value['before'], value['after']) != ('0' * 40, '0' * 40), 'two zero OIDs')


def validate(schema, name, value):
    Draft202012Validator({'$ref': '#/$defs/' + name, '$defs': schema['$defs']}, format_checker=FORMAT).validate(value)
    semantic(name, value)


def resolve_ref(schema, reference):
    prefix = './protocol.schema.json#/$defs/'
    require(reference.startswith(prefix), 'non-local or unexpected OAS ref: ' + reference)
    name = reference[len(prefix):]
    require(name in schema['$defs'], 'missing OAS schema ref ' + name)
    return name


def check_oas(oas, schema):
    require(oas['openapi'] == '3.1.0', 'OAS version')
    require(oas['x-freeze-status'] == 'proposed', 'false freeze status')
    schemes = oas['components']['securitySchemes']
    require(schemes['WorkerMTLS']['type'] == 'mutualTLS', 'worker transport')
    require(schemes['GiteaHmac']['name'] == 'X-Gitea-Signature', 'HMAC header')
    ids = set()
    count, example_count = 0, 0
    for route, item in oas['paths'].items():
        for method, operation in item.items():
            require(method in ['get', 'post'], 'unexpected operation')
            require(operation['operationId'] not in ids, 'duplicate operationId')
            ids.add(operation['operationId'])
            count += 1
            principal = 'WorkerMTLS' if route.startswith('/internal/') else 'GiteaHmac' if 'webhooks' in route else 'UserSession'
            require(operation['security'] == [{principal: []}], 'wrong/missing identity')
            params = operation.get('parameters', [])
            if '{id}' in route:
                require(any(p['name'] == 'id' and p['in'] == 'path' and p['required'] for p in params), 'path id missing')
            if method == 'post':
                require('requestBody' in operation, 'POST request schema missing')
                if principal == 'UserSession':
                    require({'X-CSRF-Token', 'Idempotency-Key'} <= {p['name'] for p in params if p.get('required') and p['in'] == 'header'}, 'write safety headers')
            responses = operation['responses']
            require('401' in responses and '503' in responses, 'missing error contract')
            containers = list(responses.values()) + ([operation['requestBody']] if 'requestBody' in operation else [])
            for container in containers:
                for media in container.get('content', {}).values():
                    definition = resolve_ref(schema, media['schema']['$ref'])
                    require(bool(media.get('examples')), 'missing request/response example')
                    for example in media['examples'].values():
                        validate(schema, definition, example['value'])
                        example_count += 1
    require(count == 9 and len(oas['paths']) == 9, 'missing operation inventory')
    return count, example_count


def mutate(value, mutation):
    current = value
    for key in mutation['path'][:-1]:
        current = current[key]
    if mutation.get('delete'):
        del current[mutation['path'][-1]]
    else:
        current[mutation['path'][-1]] = mutation['value']


def rejects(function, label):
    try:
        function()
    except (ValueError, KeyError, TypeError) as exc:
        return str(type(exc).__name__)
    # jsonschema exceptions derive from neither ValueError nor KeyError.
    except Exception as exc:
        from jsonschema.exceptions import ValidationError
        if isinstance(exc, ValidationError):
            return 'ValidationError'
        raise
    raise ValueError('negative check did not reject: ' + label)


def check_links(files):
    count = 0
    for file in files:
        text = file.read_text()
        for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', text):
            if re.match(r'(https?://|mailto:)', link):
                continue
            target, _, anchor = link.partition('#')
            path = (file.parent / target).resolve() if target else file
            require(path.is_relative_to(ROOT) and path.is_file(), 'missing local link: ' + link)
            if anchor and path.suffix == '.md':
                headings = re.findall(r'^#{1,6}\s+(.+)$', path.read_text(), flags=re.M)
                slugs = {re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-') for h in headings}
                require(anchor in slugs, 'missing anchor: ' + link)
            count += 1
    return count


def main(self_test):
    schema = read(CONTRACT / 'protocol.schema.json')
    Draft202012Validator.check_schema(schema)
    index = read(CONTRACT / 'examples/index.json')
    require(len({x['file'] for x in index}) == len(index), 'duplicate fixture index')
    require({p.name for p in (CONTRACT / 'examples').glob('*.json')} == {x['file'] for x in index} | {'index.json'}, 'unindexed examples')
    definitions = {x['file']: x['definition'] for x in index}
    for entry in index:
        validate(schema, entry['definition'], read(CONTRACT / 'examples' / entry['file']))
    negative = read(EVIDENCE / 'negative-cases.json')
    require(len({x['id'] for x in negative}) == len(negative) and len(negative) >= 35, 'negative coverage')
    for case in negative:
        value = read(CONTRACT / 'examples' / case['base'])
        mutate(value, case)
        if 'also' in case:
            mutate(value, case['also'])
        rejects(lambda: validate(schema, definitions[case['base']], value), case['id'])
    oas = read(CONTRACT / 'openapi.json')
    operations, examples = check_oas(oas, schema)
    cases = read(EVIDENCE / 'design-cases.json')
    require(len(cases) >= 40 and len({c['id'] for c in cases}) == len(cases), 'design case coverage')
    require(all(c['actual'] == 'NOT_RUN' and c['expected_effect'] and c['expected_http'] for c in cases), 'invented runtime case result')
    handoff = read(HANDOFF / 'handoff.json')
    handoff_schema = read(ROOT / 'docs/planning/ai-prompts/handoff.schema.json')
    Draft202012Validator(handoff_schema, format_checker=FORMAT).validate(handoff)
    for artifact in handoff['artifacts']:
        require((ROOT / artifact['path']).is_file(), 'handoff artifact missing')
    require(all(r['decision'] == 'pending' for r in handoff['reviews'] if r['role'] in ['B', 'D']), 'invented B/D review')
    require(not handoff['readiness']['integration_ready'], 'invented integration ready')
    require('未冻结' in (CONTRACT / 'README.md').read_text(), 'draft marker missing')
    files = [ROOT / 'docs/contracts/integration-boundaries.md', CONTRACT / 'README.md', *EVIDENCE.glob('*.md'), *HANDOFF.glob('*.md')]
    links = check_links(files)
    faults = 0
    if self_test:
        faults += bool(rejects(lambda: parse('{"a":1,"a":2}'), 'duplicate JSON'))
        faults += bool(rejects(lambda: parse('{"a":NaN}'), 'non-finite JSON'))
        for change in ['bad-ref', 'bad-auth', 'no-csrf', 'fake-freeze', 'duplicate-operation']:
            broken = copy.deepcopy(oas)
            op = broken['paths']['/platform/api/v1/scan/tasks']['post']
            if change == 'bad-ref':
                op['requestBody']['content']['application/json']['schema']['$ref'] = './absent.json'
            elif change == 'bad-auth':
                op['security'] = []
            elif change == 'no-csrf':
                op['parameters'] = []
            elif change == 'fake-freeze':
                broken['x-freeze-status'] = 'frozen'
            else:
                op['operationId'] = 'getTask'
            faults += bool(rejects(lambda: check_oas(broken, schema), change))
        faults += bool(rejects(lambda: validate(schema, 'Lease', {'task_id': 'task-001'}), 'schema required'))
    # Synthetic protocol vector only: HMAC primitive and raw bytes, no HTTP receiver.
    body = (CONTRACT / 'examples/gitea-push.json').read_bytes()
    key = b'SYNTHETIC-PUBLIC-FIXTURE-ONLY'
    signature = hmac.new(key, body, hashlib.sha256).hexdigest()
    def verify(candidate, raw):
        return bool(re.fullmatch('[0-9a-f]{64}', candidate)) and hmac.compare_digest(hmac.new(key, raw, hashlib.sha256).hexdigest(), candidate)
    require(verify(signature, body), 'HMAC positive')
    require(not verify('0' * 64, body), 'HMAC forged')
    require(not verify(signature, body + b' '), 'HMAC modified raw body')
    require(not verify('sha256=' + signature, body), 'HMAC prefix')
    require(not verify('', body), 'HMAC empty')
    inventory = sorted([*CONTRACT.rglob('*.json'), CONTRACT / 'README.md', ROOT / 'docs/contracts/integration-boundaries.md', Path(__file__), EVIDENCE / 'negative-cases.json', EVIDENCE / 'design-cases.json'])
    return {'contract_version': VERSION, 'result': 'PASS', 'layer': 'static_and_synthetic_only', 'counts': {'schema_definitions': len(schema['$defs']), 'valid_fixtures': len(index), 'rejecting_fixtures': len(negative), 'oas_operations': operations, 'oas_inline_examples': examples, 'design_cases_not_run': len(cases), 'local_links': links, 'checker_fault_injections': faults, 'synthetic_hmac_vectors': 5}, 'environment': {'python': platform.python_version(), 'jsonschema': importlib.metadata.version('jsonschema'), 'full_oas_validator': 'NOT_RUN; not installed'}, 'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'checked_at_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'artifacts_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inventory}, 'runtime': dict.fromkeys(['gitea', 'oauth_acl', 'webhook_http', 'database_queue_lease', 'scanner', 'ci', 'model', 'final_ref', 'deployment', 'independent_review'], 'NOT_RUN')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    try:
        report = main(args.self_test)
    except Exception as error:
        report = {'result': 'FAIL', 'error': str(error)}
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'artifacts_sha256'}, ensure_ascii=False, indent=2))
    sys.exit(0 if report['result'] == 'PASS' else 1)
