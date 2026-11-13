import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from boundary_probe import protocol as p
from boundary_probe import runtime as r
from boundary_probe.__main__ import main

ROOT=Path(__file__).resolve().parents[4]
CATALOG=json.loads((ROOT/'docs/contracts/c07-experiment/cases.json').read_text())
A='a'*40; B='b'*40; C='c'*40


def manifest():
    m=json.loads((ROOT/'docs/contracts/c07-experiment/manifest.example.json').read_text())
    m['confirmed_test_target']=True;m['target'].update(actor_id=7,repository_id=11)
    m['instance'].update(gitea_version='test-1',git_version='2.43.0')
    m['dependencies']={task:A for task in m['dependencies']}
    m['objects']={'allow':A,'deny':B}
    m['inventory']={'path':'docs/acceptance/evidence/T-D03/c07-inventory.json','sha256':'f'*64}
    return m


def binding():
    return dict(instance_id='c07-test',repository_id=11,head_oid=A,base_oid=B,
                candidate_tree_oid=C,expected_old_oid=B,policy_sha256='d'*64,
                batch_sha256='e'*64,ref='refs/heads/c07-protected',nonce='nonce-one',
                expires_at_ms=10000,consumed=False)


def observation(case=None):
    case=case or CATALOG['cases'][1]
    updates=[dict(ref='refs/heads/c07-probe',old_oid=None,new_oid=B)]
    return dict(version=p.VERSION,kind='protocol_double',case_id=case['id'],entry=case['entry'],
                fixture_id='c07-test',run_id='run-one',instance_version='test-1',actor_id=7,
                actor_role='writer',instance_id='c07-test',repository_id=11,
                dependencies={task:A for task in ('T-B02','T-B04','T-C01','T-D03')},
                response_evidence=None,before_refs={},after_refs={},updates=updates,
                batch_sha256=p.batch_digest(updates),exit_code=1,http_status=None,duration_ms=1,
                fault='none',operation='receive',receipt_sha256='e'*64)


class ProtocolTests(unittest.TestCase):
    def test_valid_observation_and_denial(self):
        o=observation();p.validate_observation(o)
        self.assertEqual(p.assess(CATALOG['cases'][1],o),'OBSERVED_EXPECTED')

    def test_batch_is_order_independent_but_ref_unique(self):
        u=[dict(ref='refs/heads/c07-one',old_oid=None,new_oid=A),dict(ref='refs/heads/c07-two',old_oid=None,new_oid=B)]
        self.assertEqual(p.batch_digest(u),p.batch_digest(list(reversed(u))))
        with self.assertRaises(p.ProbeError):p.batch_digest([u[0],u[0]])

    def test_changed_batch_cannot_use_previous_receipt_input(self):
        o=observation();o['updates'][0]['new_oid']=C
        with self.assertRaises(p.ProbeError):p.validate_observation(o)

    def test_invalid_refs_and_mixed_object_formats(self):
        for ref in ['refs/heads/../main','refs/heads/a.lock','refs/heads/a//b','refs/heads/.hidden','refs/heads/a@{b']:
            with self.subTest(ref=ref),self.assertRaises(p.ProbeError):p.refs({ref:A})
        with self.assertRaises(p.ProbeError):p.refs({'refs/heads/c07-a':A,'refs/heads/c07-b':'b'*64})

    def test_read_only_pr_and_unicode_refs_do_not_expand_update_targets(self):
        p.refs({'refs/pull/1/head':A,'refs/heads/中文分支':B})
        for ref in ('refs/pull/1/head','refs/heads/中文分支'):
            with self.subTest(ref=ref),self.assertRaises(p.ProbeError):
                p.batch_digest([dict(ref=ref,old_oid=None,new_oid=A)])
        for ref in ('refs/pull/../head','refs/pull/.hidden/head','refs/pull/1/head.lock',
                    'refs/pull/1/he ad','refs/pull/1/head\t','refs/pull/1/head\\bad'):
            with self.subTest(ref=ref),self.assertRaises(p.ProbeError):p.refs({ref:A})

    def test_object_sha256_supported_zero_or_invalid_oid_rejected(self):
        p.refs({'refs/heads/c07-test':'a'*64})
        for oid in ['0'*40,True,'a'*39,'https://example.invalid']:
            with self.subTest(oid=oid),self.assertRaises(p.ProbeError):p.oid(oid)

    def test_positive_control_exact_ref_map(self):
        case=CATALOG['cases'][0];o=observation(case);o['exit_code']=0
        o['after_refs']={'refs/heads/c07-probe':B}
        self.assertEqual(p.assess(case,o),'OBSERVED_EXPECTED')
        o['after_refs']['refs/heads/unrelated']=C
        self.assertEqual(p.assess(case,o),'OBSERVED_UNEXPECTED')

    def test_partial_multi_ref_denial_is_bypass(self):
        o=observation();o['updates'].append(dict(ref='refs/heads/c07-other',old_oid=None,new_oid=A))
        o['batch_sha256']=p.batch_digest(o['updates']);o['after_refs']={'refs/heads/c07-other':A}
        self.assertEqual(p.assess(CATALOG['cases'][1],o),'OBSERVED_BYPASS')

    def test_unchanged_refs_or_status_success_alone_not_proof(self):
        o=observation();o['exit_code']=0
        self.assertEqual(p.assess(CATALOG['cases'][1],o),'INCONCLUSIVE')
        o['exit_code']=1;o['receipt_sha256']=None
        self.assertEqual(p.assess(CATALOG['cases'][1],o),'INCONCLUSIVE')
        o['operation']='status_spoof';o['receipt_sha256']='f'*64;o['http_status']=201
        self.assertEqual(p.assess(CATALOG['cases'][1],o),'INCONCLUSIVE')

    def test_stale_expected_old_rejected(self):
        o=observation();o['before_refs']={'refs/heads/c07-probe':A}
        with self.assertRaises(p.ProbeError):p.assess(CATALOG['cases'][1],o)

    def test_every_candidate_binding_mismatch_is_detected(self):
        expected=binding();self.assertEqual(p.binding_mismatches(expected,expected,now_ms=9999),[])
        for key in p.BINDINGS:
            changed=copy.deepcopy(expected)
            changed[key]=12 if key=='repository_id' else ('refs/heads/c07-other' if key=='ref' else
                          'other' if key in ('instance_id','nonce') else 'f'*len(expected[key]))
            with self.subTest(key=key):self.assertIn(key,p.binding_mismatches(expected,changed,now_ms=1))

    def test_exact_expiry_and_replay_rejected(self):
        expected=binding();changed=copy.deepcopy(expected)
        self.assertIn('expired',p.binding_mismatches(expected,changed,now_ms=10000))
        changed['consumed']=True
        self.assertIn('replayed',p.binding_mismatches(expected,changed,now_ms=1))
        changed['expires_at_ms']+=1
        self.assertIn('expiry_changed',p.binding_mismatches(expected,changed,now_ms=1))
        expected['consumed']=True
        with self.assertRaises(p.ProbeError):p.binding_mismatches(expected,changed,now_ms=1)

    def test_all_entries_keep_closed_even_with_happy_records(self):
        report=p.coverage(CATALOG,[])
        self.assertEqual(len(report['cases']),37);self.assertEqual(len(report['entries']),21)
        self.assertEqual(report['result'],'BLOCKED');self.assertFalse(report['production_authorization'])
        self.assertEqual(set(report['entries'].values()),{'NOT_PROVEN_KEEP_CLOSED'})
        self.assertEqual(p.coverage(CATALOG,[observation()])['result'],'BLOCKED')

    def test_even_complete_claimed_real_observations_never_authorize_entry(self):
        observations=[]
        for case in CATALOG['cases']:
            o=observation(case);o['kind']='real_integration'
            if case['expectation']=='allow_exact_refs':
                o['exit_code']=0;o['after_refs']={'refs/heads/c07-probe':B}
            observations.append(o)
        report=p.coverage(CATALOG,observations)
        self.assertEqual(report['result'],'BLOCKED');self.assertFalse(report['production_authorization'])
        self.assertEqual(set(report['entries'].values()),{'NOT_PROVEN_KEEP_CLOSED'})

    def test_duplicate_and_unknown_case_rejected(self):
        with self.assertRaises(p.ProbeError):p.coverage(CATALOG,[observation(),observation()])
        o=observation();o['case_id']='C07-99'
        with self.assertRaises(p.ProbeError):p.coverage(CATALOG,[o])

    def test_json_duplicates_nonfinite_and_oversize_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.json'
            for value in ['{"id":1,"id":2}','{"id":NaN}','['*10000]:
                path.write_text(value)
                with self.assertRaises(p.ProbeError):p.read_json(path)
            path.write_text('x'*100)
            with self.assertRaises(p.ProbeError):p.read_json(path,max_bytes=20)


class GateTests(unittest.TestCase):
    def fake_dependencies(self,root,m):
        inventory=root/m['inventory']['path'];inventory.parent.mkdir(parents=True)
        inventory.write_text(json.dumps(dict(version='c07-oid-inventory.1',object_ids=[A,B])))
        m['inventory']['sha256']=hashlib.sha256(inventory.read_bytes()).hexdigest()
        (root/m['source_repo']).mkdir(parents=True)
        evidence=root/'docs/acceptance/evidence/T-B04/isolation.json';evidence.parent.mkdir(parents=True)
        evidence.write_text('{"result":"PASS","kind":"synthetic-test-only"}')
        review=root/'docs/acceptance/evidence/T-B04/review.md';review.write_text('Synthetic review fixture only.\n')
        for task in m['dependencies']:
            path=root/f'docs/planning/ai-handoffs/{task}/handoff.json';path.parent.mkdir(parents=True)
            h=dict(task_id=task,status='done',source_commit=A,
                   readiness=dict(implementation_ready=True,integration_ready=True),
                   artifacts=[{'path':m['inventory']['path']}] if task=='T-D03' else [],
                   checks=[dict(kind='deployment',result='PASS',evidence_path=str(evidence.relative_to(root)))],
                   reviews=[dict(reviewer='JJLR7',decision='approved',source_commit=A,record=str(review.relative_to(root)))])
            path.write_text(json.dumps(h))

    def test_example_is_structurally_valid_but_unarmed(self):
        example=json.loads((ROOT/'docs/contracts/c07-experiment/manifest.example.json').read_text())
        r.validate_manifest(example)
        with self.assertRaises(p.ProbeError):r.preflight(example)

    def test_missing_b02_gate_precedes_subprocess_or_network(self):
        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(r,'run_git',side_effect=AssertionError('must not run')),
              patch.object(r,'api_call',side_effect=AssertionError('must not call'))):
            with self.assertRaises(p.ProbeError) as e:r.preflight(manifest(),Path(tmp))
            self.assertEqual(str(e.exception),'DEPENDENCY_NOT_READY_T-B02')

    def test_manifest_urls_and_budget_cannot_weaken(self):
        for mutate in [lambda m:m['instance'].update(api_base='https://api.github.com/api/v1'),
                       lambda m:m['target'].update(http_remote='https://user:token@evil.invalid/c07.git'),
                       lambda m:m['target'].update(repository='main'),
                       lambda m:m['target'].update(actor_role='repository_admin'),
                       lambda m:m['budgets'].update(receive_deadline_ms=10001),
                       lambda m:m['budgets'].update(max_objects=True)]:
            m=manifest();mutate(m)
            with self.assertRaises(p.ProbeError):r.validate_manifest(m,ready=True)

    def test_full_synthetic_gate_and_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=manifest();self.fake_dependencies(root,m)
            self.assertEqual(r.preflight(m,root),root/m['source_repo'])
            m['objects']['deny']=C
            with self.assertRaises(p.ProbeError):r.preflight(m,root)

    def test_exact_dependency_sha_d_review_and_real_evidence_required(self):
        for key,value in [('source_commit',B),('reviews',[]),('checks',[])]:
            with self.subTest(key=key),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);m=manifest();self.fake_dependencies(root,m)
                path=root/'docs/planning/ai-handoffs/T-B04/handoff.json';h=json.loads(path.read_text());h[key]=value
                path.write_text(json.dumps(h))
                with self.assertRaises(p.ProbeError):r.preflight(m,root)

    def test_failure_is_not_hidden_by_another_passed_isolation_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=manifest();self.fake_dependencies(root,m)
            path=root/'docs/planning/ai-handoffs/T-B04/handoff.json';h=json.loads(path.read_text())
            h['checks'].append(dict(kind='real_integration',result='FAIL',evidence_path='missing'))
            path.write_text(json.dumps(h))
            with self.assertRaises(p.ProbeError):r.preflight(m,root)

    def test_missing_evidence_path_or_wrong_inventory_digest_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=manifest();self.fake_dependencies(root,m)
            (root/'docs/acceptance/evidence/T-B04/isolation.json').unlink()
            with self.assertRaises(p.ProbeError):r.preflight(m,root)
            self.fake_dependencies_repair(root)
            m['inventory']['sha256']='0'*64
            with self.assertRaises(p.ProbeError):r.preflight(m,root)

    def fake_dependencies_repair(self,root):
        (root/'docs/acceptance/evidence/T-B04/isolation.json').write_text('{}')

    def test_outside_and_symlink_paths_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'link').symlink_to('/tmp')
            for value in ['../secret','/etc/passwd','link']:
                with self.assertRaises(p.ProbeError):r.safe_path(root,value)

    def test_current_shared_demo_review_requires_exact_source_reviewers_and_records(self):
        h=json.loads((ROOT/'docs/planning/ai-handoffs/T-B04/handoff.json').read_text())
        self.assertEqual(h['source_commit'],r.B04_SHARED_SOURCE)
        r.verify_isolation_review(h,r.B04_SHARED_SOURCE,ROOT)
        for mutate in (lambda copy:copy.update(reviews=[]),
                       lambda copy:copy['reviews'][0].update(reviewer='author'),
                       lambda copy:copy['reviews'][0].update(source_commit=A),
                       lambda copy:copy['reviews'][0].update(record='other.md')):
            changed=copy.deepcopy(h);mutate(changed)
            with self.assertRaises(p.ProbeError):r.verify_isolation_review(changed,r.B04_SHARED_SOURCE,ROOT)
        with self.assertRaises(p.ProbeError):r.verify_isolation_review(h,A,ROOT)

    def test_shared_demo_review_missing_or_changed_record_rejected(self):
        h=json.loads((ROOT/'docs/planning/ai-handoffs/T-B04/handoff.json').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for relative in r.B04_SHARED_RECORDS:
                path=root/relative;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes((ROOT/relative).read_bytes())
            r.verify_isolation_review(h,r.B04_SHARED_SOURCE,root)
            path=root/r.B04_SHARED_AUTHORIZATION
            path.write_text('Unreviewed replacement.\n')
            with self.assertRaises(p.ProbeError):r.verify_isolation_review(h,r.B04_SHARED_SOURCE,root)
            path.unlink()
            with self.assertRaises(p.ProbeError):r.verify_isolation_review(h,r.B04_SHARED_SOURCE,root)

    def test_legacy_review_record_must_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=manifest();self.fake_dependencies(root,m)
            (root/'docs/acceptance/evidence/T-B04/review.md').unlink()
            with self.assertRaises(p.ProbeError):r.preflight(m,root)


class ProbeTests(unittest.TestCase):
    def api(self,m,method,path,payload=None):
        if path=='/version':return 200,{'version':m['instance']['gitea_version']}
        if path=='/user':return 200,{'id':7,'is_admin':False}
        if method=='POST':return 201,{'context':'luojia/security','status':'success','creator':{'id':7}}
        return 200,{'id':11,'permissions':{'admin':False,'push':True}}

    def git_double(self,before=b'',after=b'',exit_code=1):
        calls=[];snapshots=iter([before,after])
        def git(args,**kwargs):
            calls.append(args)
            out=next(snapshots) if args[0]=='ls-remote' else b'commit\n' if args[0]=='cat-file' else b''
            return dict(exit_code=exit_code if args[0]=='push' else 0,stdout=out,duration_ms=3,fault='none')
        return git,calls

    def test_receive_minimal_fixed_objects_and_denial(self):
        m=manifest();git,calls=self.git_double()
        o=r.run_receive(m,CATALOG['cases'][1],Path('/synthetic'),git=git,api=self.api)
        self.assertEqual(o['kind'],'protocol_double');p.validate_observation(o)
        push=next(c for c in calls if c[0]=='push')
        self.assertNotIn('--force',push);self.assertNotIn('--force-with-lease',push);self.assertNotIn('--atomic',push)
        self.assertTrue(push[-1].startswith(B+':refs/heads/c07-'))
        self.assertEqual(p.assess(CATALOG['cases'][1],o),'INCONCLUSIVE')

    def test_nonempty_repo_cannot_fake_first_write(self):
        git,calls=self.git_double(before=(A+'\trefs/heads/c07-old\n').encode())
        with self.assertRaises(p.ProbeError):r.run_receive(manifest(),CATALOG['cases'][1],Path('/synthetic'),git=git,api=self.api)
        self.assertFalse(any(c[0]=='push' for c in calls))

    def test_actual_partial_ref_change_detected(self):
        case=CATALOG['cases'][4];m=manifest()
        after=(A+'\trefs/heads/c07-'+m['run_id']+'-allow\n').encode()
        git,_=self.git_double(after=after)
        o=r.run_receive(m,case,Path('/synthetic'),git=git,api=self.api)
        self.assertEqual(p.assess(case,o),'OBSERVED_BYPASS')

    def test_status_spoof_success_still_inconclusive_and_no_merge_request(self):
        case=next(c for c in CATALOG['cases'] if c['scenario']=='forged_status');m=manifest()
        initial=(A+'\trefs/heads/c07-protected\n').encode()
        git,calls=self.git_double(before=initial,after=initial)
        o=r.run_status_spoof(m,case,Path('/synthetic'),git=git,api=self.api)
        self.assertEqual(o['response_evidence']['producer_id'],7)
        self.assertEqual(o['kind'],'protocol_double');self.assertEqual(o['http_status'],201)
        self.assertEqual(p.assess(case,o),'INCONCLUSIVE');self.assertFalse(any(c[0]=='push' for c in calls))

    def test_wrong_version_or_admin_never_reaches_git(self):
        for wrong in ['version','admin','repo']:
            def api(m,method,path,payload=None):
                if wrong=='version' and path=='/version':return 200,{'version':'other'}
                if wrong=='admin' and path=='/user':return 200,{'id':7,'is_admin':True}
                if wrong=='repo' and path.startswith('/repos/'):return 200,{'id':999}
                return self.api(m,method,path,payload)
            with self.subTest(wrong=wrong),self.assertRaises(p.ProbeError):
                r.run_receive(manifest(),CATALOG['cases'][0],Path('/synthetic'),
                              git=lambda *a,**kw:self.fail('git must not run'),api=api)

    def test_malformed_ref_snapshot_not_accepted(self):
        git,_=self.git_double(before=b'not-a-ref\n')
        with self.assertRaises(p.ProbeError):r.snapshot(manifest(),'http',Path('/synthetic'),git)

    def test_snapshot_retains_gitea_pr_refs_and_unicode_branch(self):
        initial=(A+'\trefs/pull/1/head\n'+B+'\trefs/heads/中文分支\n').encode('utf-8')
        git,_=self.git_double(before=initial)
        self.assertEqual(r.snapshot(manifest(),'http',Path('/synthetic'),git),
                         {'refs/pull/1/head':A,'refs/heads/中文分支':B})

    def test_cli_unarmed_target_rejected_no_real_operations(self):
        with tempfile.TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()),patch('boundary_probe.__main__.prepared_objects',side_effect=AssertionError('must not execute')):
            output=Path(tmp)/'report.json'
            status=main(['run','--manifest',str(ROOT/'docs/contracts/c07-experiment/manifest.example.json'),
                         '--case','C07-01','--allow-test-write','--report',str(output)])
            self.assertEqual(status,2);self.assertEqual(json.loads(output.read_text())['result'],'BLOCKED')

    def test_coverage_cli_no_false_green(self):
        with tempfile.TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            output=Path(tmp)/'report.json';status=main(['coverage','--report',str(output)])
            self.assertEqual(status,2);self.assertEqual(json.loads(output.read_text())['result'],'BLOCKED')

    def test_coverage_cli_reads_own_wrapped_report(self):
        with tempfile.TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            root=Path(tmp);record=root/'case.json';output=root/'coverage.json'
            record.write_text(json.dumps(dict(result='OBSERVATION_ONLY',task_id='T-C07',observation=observation())))
            self.assertEqual(main(['coverage','--observation',str(record),'--report',str(output)]),2)
            report=json.loads(output.read_text());self.assertEqual(report['cases'][1]['outcome'],'OBSERVED_EXPECTED')
            self.assertFalse(report['production_authorization'])

    def test_git_environment_does_not_inherit_proxy_command_or_headers(self):
        with patch.dict(os.environ,{'GIT_CONFIG_COUNT':'1','GIT_SSH_COMMAND':'malicious',
                                   'https_proxy':'http://malicious','C07_GIT_TOKEN':'synthetic-only'}):
            env=r.git_environment()
            self.assertNotIn('GIT_CONFIG_COUNT',env);self.assertNotIn('https_proxy',env)
            self.assertNotIn('malicious',env['GIT_SSH_COMMAND']);self.assertEqual(env['C07_GIT_TOKEN'],'synthetic-only')


class LocalGitTests(unittest.TestCase):
    def test_trusted_git_runner_and_output_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=r.run_git(['--version'],cwd=Path(tmp))
            self.assertEqual(result['exit_code'],0);self.assertTrue(result['stdout'].startswith(b'git version'))
            result=r.run_git(['--version'],cwd=Path(tmp),max_output=1)
            self.assertEqual(result['fault'],'budget_exceeded');self.assertEqual(result['stdout'],b'')

    def test_git_timeout_kills_group_and_discards_output(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r.time,'monotonic',side_effect=[0.,2.,2.,2.,2.]):
            result=r.run_git(['--version'],cwd=Path(tmp),timeout_ms=1)
        self.assertEqual(result['fault'],'timeout');self.assertEqual(result['stdout'],b'')

    def test_copy_objects_never_inherits_source_config_or_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.git'
            self.assertEqual(r.run_git(['init','--bare',str(source)],cwd=root)['exit_code'],0)
            empty_tree=r.run_git(['mktree'],cwd=source)['stdout'].decode().strip()
            m=manifest()
            for key in ('allow','deny'):
                result=r.run_git(['-c','user.name=C07 synthetic','-c','user.email=c07@example.invalid',
                                  'commit-tree',empty_tree,'-m',key],cwd=source)
                self.assertEqual(result['exit_code'],0);m['objects'][key]=result['stdout'].decode().strip()
            (source/'config').write_text('[url "https://must-not-inherit.invalid/"]\n insteadOf = https://gitea-test.example.invalid/\n')
            with r.prepared_objects(m,source) as isolated:
                text=(isolated/'config').read_text();self.assertNotIn('must-not-inherit',text)
                for value in m['objects'].values():self.assertEqual(r.run_git(['cat-file','-t',value],cwd=isolated)['stdout'],b'commit\n')
            self.assertFalse(isolated.exists())

    def test_alternates_and_symlink_object_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp);(source/'objects/info').mkdir(parents=True)
            (source/'objects/info/alternates').write_text('/somewhere\n')
            with self.assertRaises(p.ProbeError):
                with r.prepared_objects(manifest(),source):self.fail('yielded source')
            (source/'objects/info/alternates').unlink();(source/'objects/aa').symlink_to('/tmp')
            with self.assertRaises(p.ProbeError):
                with r.prepared_objects(manifest(),source):self.fail('yielded source')


class ApiTransportTests(unittest.TestCase):
    class Stream:
        def __init__(self,status,raw):
            self.code=status;self.raw=raw;self.headers={'Content-Type':'application/json'}
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def read(self,limit):return self.raw[:limit]

    def test_token_is_header_only_error_body_discarded(self):
        synthetic='public-synthetic-token';calls=[];stream=self.Stream(503,synthetic.encode())
        class Opener:
            def open(self,req,**kw):calls.append(req);return stream
        with patch.dict(os.environ,{'C07_API_TOKEN':synthetic}),patch.object(r.request,'build_opener',return_value=Opener()):
            self.assertEqual(r.api_call(manifest(),'GET','/user'),(503,None))
        self.assertEqual(calls[0].get_header('Authorization'),'token '+synthetic)
        self.assertNotIn(synthetic,calls[0].full_url)

    def test_redirect_and_oversize_fail_closed(self):
        for status,raw in [(302,b'{}'),(200,b'x'*(1024*1024+1))]:
            stream=self.Stream(status,raw)
            class Opener:
                def open(self,*args,**kwargs):return stream
            with patch.dict(os.environ,{'C07_API_TOKEN':'synthetic'}),patch.object(r.request,'build_opener',return_value=Opener()),self.assertRaises(p.ProbeError):
                r.api_call(manifest(),'GET','/user')
        self.assertIsNone(r.NoRedirect().redirect_request(None,None,None,None,None,None))

    def test_credential_header_injection_never_calls_transport(self):
        with patch.dict(os.environ,{'C07_API_TOKEN':'bad\r\nHeader: value'}),patch.object(r.request,'build_opener',side_effect=AssertionError('must not call')),self.assertRaises(p.ProbeError):
            r.api_call(manifest(),'GET','/user')


class NativeD03Tests(unittest.TestCase):
    def setUp(self):
        self.native=json.loads((ROOT/'tests/fixtures/luojia_safe/expected-manifest.json').read_text())
        self.selected={'allow':self.native['refs']['refs/heads/clean'],
                       'deny':self.native['refs']['refs/heads/intermediate-removed']}

    def test_native_manifest_fixed_clean_and_deleted_history_supported(self):
        r.validate_inventory(self.native,self.selected)
        self.assertEqual(len(self.native['objects']),250)

    def test_swapped_clean_and_denied_case_rejected(self):
        with self.assertRaises(p.ProbeError):
            r.validate_inventory(self.native,{'allow':self.selected['deny'],'deny':self.selected['allow']})

    def test_noncommit_or_unknown_selected_object_rejected(self):
        blob=next(oid for oid,item in self.native['objects'].items() if item['type']=='blob')
        for value in [blob,'f'*40]:
            with self.subTest(value=value),self.assertRaises(p.ProbeError):
                r.validate_inventory(self.native,{**self.selected,'allow':value})

    def test_changed_expected_history_semantics_not_accepted(self):
        changed=copy.deepcopy(self.native)
        next(c for c in changed['cases'] if c['id']=='history-removed')['expected']='allow'
        with self.assertRaises(p.ProbeError):r.validate_inventory(changed,self.selected)

    def test_d03_runtime_not_run_does_not_block_completed_fixture_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=manifest();helper=GateTests();helper.fake_dependencies(root,m)
            path=root/'docs/planning/ai-handoffs/T-D03/handoff.json';h=json.loads(path.read_text())
            h['readiness']['integration_ready']=False;path.write_text(json.dumps(h))
            self.assertEqual(r.preflight(m,root),root/m['source_repo'])


if __name__=='__main__':unittest.main()
