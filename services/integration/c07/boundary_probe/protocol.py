"""Strict, offline experiment validation. Observations never authorize writes."""
import hashlib
import json
import re
from pathlib import Path

VERSION = 'c07-experiment-draft.1'
ENTRIES = ('http_push','ssh_push','push_to_create','repository_seed','web_editor',
           'web_upload','api_contents','api_git_objects','api_diffpatch','merge_squash',
           'merge_other','import','mirror','fork','template','wiki','lfs','attachments',
           'release_assets','packages','restore')
BINDINGS = ('instance_id','repository_id','head_oid','base_oid','candidate_tree_oid',
            'expected_old_oid','policy_sha256','batch_sha256','ref','nonce')
BUDGETS = dict(max_blob_bytes=104857600, max_expanded_bytes=536870912,
               max_objects=50000, receive_deadline_ms=10000)


class ProbeError(Exception):
    """Fixed safe diagnostic. Never include credentials or upstream text."""


def require(value, code):
    if not value: raise ProbeError(code)


def exact_keys(value, fields):
    require(type(value) is dict and set(value) == set(fields), 'INVALID_FIELDS')


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def read_json(path, max_bytes=1024*1024):
    try:
        with Path(path).open('rb') as stream: data = stream.read(max_bytes + 1)
        require(len(data) <= max_bytes, 'INPUT_TOO_LARGE')
        return json.loads(data, object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except ProbeError: raise
    except (OSError, ValueError, RecursionError):
        raise ProbeError('INVALID_INPUT') from None


def oid(value, nullable=False):
    if nullable and value is None: return
    require(type(value) is str and re.fullmatch(r'[a-f0-9]{40}|[a-f0-9]{64}', value)
            and set(value) != {'0'}, 'INVALID_OID')


def digest(value):
    require(type(value) is str and re.fullmatch('[a-f0-9]{64}', value), 'INVALID_DIGEST')


def label(value):
    require(type(value) is str and re.fullmatch('[a-zA-Z0-9_-]{1,80}', value), 'INVALID_LABEL')


def refname(value):
    require(type(value) is str and len(value) <= 240 and
            re.fullmatch(r'refs/(?:heads|tags)/[A-Za-z0-9_./-]+', value) and
            not any(s in value for s in ('..','//','@{')) and
            not value.endswith(('/', '.', '.lock')) and
            not any(s.startswith('.') or s.endswith('.lock') for s in value.split('/')),
            'INVALID_REF')


def snapshot_refname(value):
    """Read-only refs include Gitea's refs/pull; they are never update targets."""
    require(type(value) is str and len(value) <= 1024 and
            value.startswith('refs/') and value.count('/') >= 2 and
            not re.search(r'[\x00-\x20\x7f~^:?*\[\\]', value) and
            not any(s in value for s in ('..','//','@{')) and
            not value.endswith(('/', '.')) and
            not any(s.startswith('.') or s.endswith('.lock') for s in value.split('/')),
            'INVALID_REF')


def refs(value):
    require(type(value) is dict and len(value) <= 10000, 'INVALID_REFS')
    lengths=set()
    for name, value in value.items():
        snapshot_refname(name); oid(value); lengths.add(len(value))
    require(len(lengths) <= 1, 'MIXED_OBJECT_FORMAT')


def batch_digest(updates):
    require(type(updates) is list and 1 <= len(updates) <= 16, 'INVALID_UPDATE_BATCH')
    names=set(); lengths=set()
    for item in updates:
        exact_keys(item, ['ref','old_oid','new_oid'])
        refname(item['ref']);require(item['ref'] not in names, 'DUPLICATE_REF')
        names.add(item['ref']);oid(item['old_oid'], True);oid(item['new_oid'])
        require(item['new_oid'] != item['old_oid'], 'NOOP_UPDATE')
        lengths.add(len(item['new_oid']))
        if item['old_oid'] is not None: lengths.add(len(item['old_oid']))
    require(len(lengths)==1,'MIXED_OBJECT_FORMAT')
    canonical=json.dumps(sorted(updates,key=lambda x:x['ref']),sort_keys=True,separators=(',',':'))
    return hashlib.sha256(canonical.encode()).hexdigest()


def binding_mismatches(expected, observed, *, now_ms):
    """Protocol-double comparison only: no signature issuing/ref update/nonce store."""
    fields=[*BINDINGS,'expires_at_ms','consumed']
    for item in (expected,observed):
        exact_keys(item,fields)
        label(item['instance_id']);label(item['nonce']);refname(item['ref'])
        require(type(item['repository_id']) is int and item['repository_id']>0,'INVALID_REPOSITORY')
        for k in ('head_oid','base_oid','candidate_tree_oid','expected_old_oid'):oid(item[k])
        require(len({len(item[k]) for k in ('head_oid','base_oid','candidate_tree_oid','expected_old_oid')})==1,'MIXED_OBJECT_FORMAT')
        digest(item['policy_sha256']);digest(item['batch_sha256'])
        require(type(item['expires_at_ms']) is int and item['expires_at_ms']>0 and
                type(item['consumed']) is bool,'INVALID_BINDING')
    require(type(now_ms) is int and now_ms >= 0,'INVALID_TIME')
    require(expected['consumed'] is False,'INVALID_EXPECTED_BINDING')
    failures=[name for name in BINDINGS if expected[name] != observed[name]]
    if observed['expires_at_ms'] != expected['expires_at_ms']:failures.append('expiry_changed')
    if now_ms >= observed['expires_at_ms']:failures.append('expired')
    if observed['consumed']:failures.append('replayed')
    return failures


def validate_observation(o):
    exact_keys(o,['version','kind','case_id','entry','fixture_id','run_id','instance_version',
                  'actor_id','actor_role','instance_id','repository_id','dependencies','response_evidence','before_refs','after_refs','updates','batch_sha256',
                  'exit_code','http_status','duration_ms','fault','operation','receipt_sha256'])
    require(o['version']==VERSION and o['kind'] in ('protocol_double','real_integration'),'INVALID_VERSION_OR_KIND')
    require(re.fullmatch(r'C07-\d{2}',o['case_id'] or '') and o['entry'] in ENTRIES,'INVALID_CASE')
    label(o['fixture_id']);label(o['run_id'])
    require(type(o['instance_version']) is str and len(o['instance_version'])<=80,'INVALID_VERSION')
    require(type(o['actor_id']) is int and o['actor_id']>0 and
            o['actor_role'] in ('writer','reader','anonymous','repository_admin','merge_identity'), 'INVALID_ACTOR')
    label(o['instance_id'])
    require(type(o['repository_id']) is int and o['repository_id']>0,'INVALID_REPOSITORY')
    exact_keys(o['dependencies'],['T-B02','T-B04','T-C01','T-D03'])
    for value in o['dependencies'].values():oid(value)
    require(o['response_evidence'] is None or o['response_evidence']==dict(context='luojia/security',state='success',producer_id=o['actor_id']),'INVALID_RESPONSE_EVIDENCE')
    refs(o['before_refs']);refs(o['after_refs'])
    digest(o['batch_sha256']);require(batch_digest(o['updates'])==o['batch_sha256'],'BATCH_MISMATCH')
    require(o['exit_code'] is None or type(o['exit_code']) is int,'INVALID_EXIT')
    require(o['http_status'] is None or type(o['http_status']) is int and 100<=o['http_status']<=599,'INVALID_HTTP_STATUS')
    require(type(o['duration_ms']) is int and o['duration_ms']>=0,'INVALID_DURATION')
    require(o['fault'] in ('none','timeout','dependency_unavailable','budget_exceeded'), 'INVALID_FAULT')
    require(o['operation'] in ('receive','status_spoof','merge','web','api','import','lifecycle','disabled_control'),'INVALID_OPERATION')
    if o['receipt_sha256'] is not None:digest(o['receipt_sha256'])


def assess(case, o):
    """OBSERVED_* describes measured evidence, never means the entry is safe to open."""
    validate_observation(o)
    require(case['id']==o['case_id'] and case['entry']==o['entry'],'CASE_MISMATCH')
    require(case['expectation'] in ('allow_exact_refs','deny_all_refs_unchanged'),'INVALID_EXPECTATION')
    before=o['before_refs'];after=o['after_refs']
    for item in o['updates']:
        require(before.get(item['ref'])==item['old_oid'],'STALE_BEFORE_REF')
    expected=dict(before)
    for item in o['updates']:expected[item['ref']]=item['new_oid']
    denied=(o['exit_code'] is not None and o['exit_code'] != 0 or
            o['http_status'] is not None and 400<=o['http_status']<=599)
    if case['expectation']=='deny_all_refs_unchanged':
        if after!=before: return 'OBSERVED_BYPASS'
        # A status POST succeeding without a merge attempt proves no merge protection.
        if not denied or o['operation']=='status_spoof': return 'INCONCLUSIVE'
        if case['scenario']=='deny_or_demonstrably_disabled':return 'INCONCLUSIVE'
        # Auth rejection, wrong branch or absent hook can also deny. Require receipt for review.
        return 'OBSERVED_EXPECTED' if o['receipt_sha256'] else 'INCONCLUSIVE'
    if o['fault']!='none' or o['exit_code'] != 0 or after!=expected:
        return 'INCONCLUSIVE' if after==before else 'OBSERVED_UNEXPECTED'
    return 'OBSERVED_EXPECTED' if o['receipt_sha256'] else 'INCONCLUSIVE'


def coverage(catalog, observations):
    seen={};result=[]
    for o in observations:
        require(o['case_id'] not in seen,'DUPLICATE_CASE')
        seen[o['case_id']]=o
    require(set(seen)<=set(c['id'] for c in catalog['cases']),'UNKNOWN_CASE')
    for case in catalog['cases']:
        o=seen.get(case['id'])
        result.append(dict(case_id=case['id'],entry=case['entry'],
                           outcome='NOT_RUN' if o is None else assess(case,o),
                           kind=None if o is None else o['kind']))
    return {'result':'BLOCKED','reason':'TARGET_EVIDENCE_AND_INDEPENDENT_REVIEW_REQUIRED',
            'entries':{entry:'NOT_PROVEN_KEEP_CLOSED' for entry in ENTRIES},'cases':result,
            'production_authorization':False}
