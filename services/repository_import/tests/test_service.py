import base64
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import quote

from services.repository_import import service as s


class ImportTests(unittest.TestCase):
    def args(self, root):
        return dict(source_url='https://github.com/example/private.git',
                    github_pat='ghp_synthetic_secret', target_path='owner/destination',
                    platform_url='https://gitea.internal', target_username='writer',
                    target_token='platform-synthetic-secret', work_root=root)

    def test_validation_never_launches_git(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s, '_run') as run:
            for source in ['https://secret@github.com/a/b', 'https://evil.example/a/b',
                           'file:///tmp/repo', 'https://github.com/a/b?x=1',
                           'https://github.com/a/../b', 'https://github.com/a/b\n']:
                args=self.args(root);args['source_url']=source
                self.assertEqual(s.import_repository(**args)['code'],'INVALID_INPUT')
            for path in ['../../escape','/absolute','user/a/b','user/repo;touch']:
                args=self.args(root);args['target_path']=path
                self.assertEqual(s.import_repository(**args)['code'],'INVALID_INPUT')
            args=self.args(root);args['github_pat']=None
            self.assertEqual(s.import_repository(**args)['code'],'INVALID_INPUT')
            run.assert_not_called()
            self.assertEqual(list(Path(root).iterdir()),[])

    def test_auth_failures_redaction_and_cleanup(self):
        cases=[('HTTP 401 authentication failed','AUTH_FAILED'),
               ('HTTP 403 permission denied','PERMISSION_DENIED'),
               ('Repository not found HTTP 404','NOT_FOUND_OR_NO_ACCESS'),
               ("fatal: repository 'https://github.com/o/course401.git/' not found",'NOT_FOUND_OR_NO_ACCESS'),
               ('Could not resolve host','NETWORK_ERROR'),
               ('SSL_read: unexpected EOF','NETWORK_ERROR'),
               ('Connection timed out','TIMEOUT')]
        for error,expected in cases:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as root:
                calls=[]
                def runner(cmd,env,timeout):
                    calls.append((cmd,env))
                    if 'clone' not in cmd:return 0,'',''
                    # Credentials never appear in argv or the clone URL.
                    self.assertNotIn(env['LJ_GIT_TOKEN'],' '.join(cmd))
                    self.assertEqual(env['LJ_GIT_USERNAME'],'x-access-token')
                    self.assertNotIn('platform-synthetic-secret',str(env))
                    return 128,'',error+' https://ghp_synthetic_secret@github.com/a/b'
                with patch.object(s,'_run',side_effect=runner):r=s.import_repository(**self.args(root))
                self.assertEqual(r['code'],expected)
                self.assertNotIn('ghp_synthetic_secret',str(r))
                self.assertEqual(list(Path(root).iterdir()),[])

    def test_nonempty_target_never_clone_or_push(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s,'_run',return_value=(0,'abc refs/heads/main\n','')) as run:
            self.assertEqual(s.import_repository(**self.args(root))['code'],'TARGET_NOT_EMPTY')
            self.assertEqual(run.call_count,1)
            self.assertEqual(list(Path(root).iterdir()),[])

    def test_timeout_output_limit_and_cleanup(self):
        for code in ['TIMEOUT','OUTPUT_LIMIT']:
            with tempfile.TemporaryDirectory() as root, patch.object(s,'_run',side_effect=s._Failure(code)):
                self.assertEqual(s.import_repository(**self.args(root))['code'],code)
                self.assertEqual(list(Path(root).iterdir()),[])

    def test_cleanup_failure_is_not_success(self):
        real=tempfile.TemporaryDirectory
        with tempfile.TemporaryDirectory() as root:
            temporary=real(dir=root)
            with patch.object(s.tempfile,'TemporaryDirectory',return_value=temporary), patch.object(temporary,'cleanup',side_effect=OSError), patch.object(s,'_run',side_effect=s._Failure('AUTH_FAILED')):
                r=s.import_repository(**self.args(root))
                self.assertEqual(r['code'],'CLEANUP_FAILED')
            temporary.cleanup()

    def test_secret_variants(self):
        token='secret/+&@value'
        basic=base64.b64encode(('x-access-token:'+token).encode()).decode()
        text=' '.join([token,quote(token,safe=''),'Authorization: Basic '+basic,'https://encoded%2Ftoken@github.com/a/b'])
        cleaned=s.redact(text,(token,'x-access-token:'+token))
        for secret in [token,quote(token,safe=''),basic,'encoded%2Ftoken']:
            self.assertNotIn(secret,cleaned)
        self.assertIn('***',cleaned)

    def test_real_git_mirror_data_via_local_transport_substitution(self):
        # Real Git objects/refs, but no GitHub credentials or live HTTPS integration.
        with tempfile.TemporaryDirectory() as root:
            base=Path(root);src=base/'source.git';dst=base/'destination.git';work=base/'tasks';work.mkdir()
            def git(*args,input=None):
                return subprocess.check_output(['git',*map(str,args)],input=input,stderr=subprocess.DEVNULL).decode().strip()
            git('init','--bare',src);git('init','--bare',dst)
            blob=git('--git-dir='+str(src),'hash-object','-w','--stdin',input=b'imported data, not executed\n')
            tree=git('--git-dir='+str(src),'mktree',input=f'100644 blob {blob}\tREADME.md\n'.encode())
            commit=git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','--git-dir='+str(src),'commit-tree',tree,input=b'fixture\n')
            for ref in ['refs/heads/main','refs/heads/second','refs/tags/v1']:
                git('--git-dir='+str(src),'update-ref',ref,commit)
            original=s._run
            seen=[]
            def transport(cmd,env,timeout):
                seen.append((list(cmd),dict(env)))
                cmd=[str(src) if x=='https://github.com/example/private.git' else str(dst) if x=='https://gitea.internal/owner/destination.git' else x for x in cmd]
                cmd.insert(1,'-c');cmd.insert(2,'protocol.file.allow=always')
                # A later config wins, so append the local fixture override after flags.
                cmd[cmd.index('protocol.allow=never')]='protocol.allow=always'
                return original(cmd,env,timeout)
            with patch.object(s,'_run',side_effect=transport):result=s.import_repository(**self.args(work))
            self.assertTrue(result['ok'],result)
            self.assertEqual(git('--git-dir='+str(src),'show-ref'),git('--git-dir='+str(dst),'show-ref'))
            git('--git-dir='+str(dst),'fsck','--full','--strict')
            self.assertEqual(list(work.iterdir()),[])
            push=[entry for entry in seen if 'push' in entry[0]][0]
            self.assertEqual(push[1]['LJ_GIT_TOKEN'],'platform-synthetic-secret')
            self.assertIn('--no-mirror',push[0]);self.assertIn('--atomic',push[0])
            self.assertNotIn('ghp_synthetic_secret',str(push))

    def test_push_rejection_and_verification_mismatch_are_not_success(self):
        for reject in [True, False]:
            with tempfile.TemporaryDirectory() as root:
                def runner(cmd, env, timeout):
                    if 'for-each-ref' in cmd:return 0,'abc refs/heads/main\n',''
                    if 'push' in cmd and reject:return 1,'','remote rejected: protected branch'
                    return 0,'',''
                with patch.object(s,'_run',side_effect=runner):r=s.import_repository(**self.args(root))
                self.assertEqual(r['code'],'PUSH_REJECTED' if reject else 'VERIFY_FAILED')
                self.assertTrue(r['target_may_have_changed'])
                self.assertEqual(list(Path(root).iterdir()),[])

    def test_internal_exception_hides_details_and_cleans(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s,'_run',side_effect=RuntimeError('ghp_synthetic_secret')):
            result=s.import_repository(**self.args(root))
            self.assertEqual(result['code'],'INTERNAL_ERROR')
            self.assertNotIn('ghp_synthetic_secret',str(result))
            self.assertEqual(list(Path(root).iterdir()),[])

    def test_status_codes_are_not_matched_inside_urls_or_hashes(self):
        for number in ['401', '403', '404']:
            text=f"fatal: unable to access 'https://github.com/o/course{number}.git/': Could not resolve host: github.com"
            self.assertEqual(s._classify(text,'clone'),'NETWORK_ERROR')
            self.assertEqual(s._classify(f'remote: rejected commit abc{number}def: protected branch','push'),'PUSH_REJECTED')
            self.assertEqual(s._classify('The requested URL returned error: '+number,'clone'),
                             {'401':'AUTH_FAILED','403':'PERMISSION_DENIED','404':'NOT_FOUND_OR_NO_ACCESS'}[number])

    def test_concurrent_target_writes_are_never_overwritten_or_deleted(self):
        for ref in ['refs/heads/main','refs/heads/user-work','refs/tags/existing','refs/notes/review']:
            with self.subTest(ref=ref),tempfile.TemporaryDirectory() as root:
                src=Path(root)/'source.git';dst=Path(root)/'destination.git';work=Path(root)/'tasks';work.mkdir()
                def git(*args):return subprocess.check_output(['git',*map(str,args)],stderr=subprocess.DEVNULL).decode().strip()
                git('init','--bare',src);git('init','--bare',dst)
                tree=git('--git-dir='+str(src),'mktree')
                oid=git('-c','user.name=Fixture','-c','user.email=f@example.invalid','--git-dir='+str(src),'commit-tree',tree,'-m','source')
                other=git('-c','user.name=Fixture','-c','user.email=f@example.invalid','--git-dir='+str(src),'commit-tree',tree,'-m','concurrent')
                git('--git-dir='+str(src),'update-ref','refs/heads/main',oid)
                original=s._run
                def transport(cmd,env,timeout):
                    if 'clone' in cmd:
                        git('--git-dir='+str(dst),'fetch',src,other)
                        git('--git-dir='+str(dst),'update-ref',ref,other)
                    cmd=[str(src) if x=='https://github.com/example/private.git' else str(dst) if x=='https://gitea.internal/owner/destination.git' else x for x in cmd]
                    cmd.insert(1,'-c');cmd.insert(2,'protocol.file.allow=always')
                    cmd[cmd.index('protocol.allow=never')]='protocol.allow=always'
                    return original(cmd,env,timeout)
                with patch.object(s,'_run',side_effect=transport):result=s.import_repository(**self.args(work))
                self.assertFalse(result['ok'],result)
                self.assertEqual(git('--git-dir='+str(dst),'rev-parse',ref),other)
                self.assertEqual(list(work.iterdir()),[])

    def test_askpass(self):
        helper=str(Path(s.__file__).with_name('askpass.py'))
        env=dict(os.environ,LJ_GIT_USERNAME='x-access-token',LJ_GIT_TOKEN='synthetic-only')
        r=subprocess.check_output([sys.executable,helper,'Password for HTTPS'],env=env)
        self.assertEqual(r,b'synthetic-only\n')
        env['LJ_GIT_TOKEN']='bad\nvalue'
        self.assertNotEqual(subprocess.run([sys.executable,helper,'Password'],env=env,capture_output=True).returncode,0)

    def test_runner_timeout_kills_descendants(self):
        with tempfile.TemporaryDirectory() as root:
            marker=Path(root)/'child-completed'
            child=f'import time,pathlib;time.sleep(1);pathlib.Path({str(marker)!r}).touch()'
            parent=f'import subprocess,sys,time;subprocess.Popen([sys.executable,"-c",{child!r}]);time.sleep(10)'
            start=time.monotonic()
            with self.assertRaises(s._Failure) as failure:
                s._run([sys.executable,'-c',parent],os.environ.copy(),0.15)
            self.assertEqual(failure.exception.code,'TIMEOUT')
            self.assertLess(time.monotonic()-start,2)
            time.sleep(1.1)
            self.assertFalse(marker.exists())

    def test_runner_output_limit(self):
        with self.assertRaises(s._Failure) as failure:
            s._run([sys.executable,'-c','print("x"*300000)'],os.environ.copy(),3)
        self.assertEqual(failure.exception.code,'OUTPUT_LIMIT')


if __name__=='__main__':unittest.main()
