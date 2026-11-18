"""Real mature-Git ref transaction experiment, NOT a Gitea platform adapter.

Only explicitly TESTING applications may use this class. It proves a local bare
repository's multi-ref locks/CAS/signature behavior, not coverage of Gitea writers.
"""
import os,select,subprocess
from pathlib import Path
from c03.app import BoundaryError
from c04.ledger import require,sha,private_bytes

class GitComponentAdapter:
    component_fixture=True
    def __init__(self,repository,allowed_signers,empty_hooks,*,repository_owner=None):
        self.repo=Path(repository).absolute();self.signers=Path(allowed_signers).absolute();self.hooks=Path(empty_hooks).absolute()
        owner=os.getuid() if repository_owner is None else repository_owner
        require(self.repo.is_dir() and not self.repo.is_symlink() and self.repo.stat().st_uid==owner,'UNTRUSTED_REPOSITORY',503)
        require(self.hooks.is_dir() and not self.hooks.is_symlink() and not any(self.hooks.iterdir()),'UNTRUSTED_HOOKS',503)
        self.signer_digest=sha(private_bytes(self.signers,16384))
        self.env={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','SSH_','LD_'))}
        self.env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_TERMINAL_PROMPT='0',GIT_NO_REPLACE_OBJECTS='1')
        self.base=['/usr/bin/git','--git-dir='+str(self.repo),'-c','safe.directory='+str(self.repo),'-c','core.hooksPath='+str(self.hooks),'-c','gpg.format=ssh','-c','gpg.ssh.program=/usr/bin/ssh-keygen','-c','gpg.ssh.allowedSignersFile='+str(self.signers)]
        require(self.run('rev-parse','--is-bare-repository').strip()=='true','UNTRUSTED_REPOSITORY',503)
    def run(self,*args):
        result=subprocess.run(self.base+list(args),capture_output=True,text=True,env=self.env,timeout=10)
        require(result.returncode==0,'GIT_COMPONENT_REFUSED',409);return result.stdout
    def inspect(self,binding):
        raw=self.run('cat-file','commit',binding['candidate_oid']);require(len(raw)<=65536,'INVALID_CANDIDATE',422)
        header=raw.split('\n\n',1)[0].splitlines()
        trees=[line[5:] for line in header if line.startswith('tree ')]
        parents=[line[7:] for line in header if line.startswith('parent ')]
        require(trees==[binding['candidate_tree_oid']] and parents==binding['parents']==[binding['base_sha']],'CANDIDATE_OBJECT_MISMATCH',409)
        # A head tree represents the squash result only if it already includes the base.
        self.run('merge-base', '--is-ancestor', binding['base_sha'], binding['head_sha'])
        require(self.run('rev-parse',binding['head_sha']+'^{tree}').strip()==binding['candidate_tree_oid'],'CANDIDATE_TREE_MISMATCH',409)
        require(sha(private_bytes(self.signers,16384))==self.signer_digest,'SIGNER_POLICY_CHANGED',409)
        self.verify_signature(binding['candidate_oid'],raw)
    def verify_signature(self,candidate_oid,raw):
        self.run('verify-commit',candidate_oid)
    def commit(self,binding,final_check):
        self.inspect(binding)
        process=subprocess.Popen(self.base+['update-ref','--stdin'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1,env=self.env)
        def send(text):process.stdin.write(text);process.stdin.flush()
        def expect(line):
            require(select.select([process.stdout],[],[],5)[0],'GIT_COMPONENT_TIMEOUT',503)
            require(process.stdout.readline().strip()==line,'REF_TRANSACTION_REJECTED',409)
        try:
            send('start\n');expect('start: ok')
            send(
                'option no-deref\n'
                f"verify {binding['head_ref']} {binding['head_sha']}\n"
                'option no-deref\n'
                f"update {binding['target_ref']} {binding['candidate_oid']} {binding['base_sha']}\n"
                'prepare\n'
            )
            expect('prepare: ok')
            # Both refs are locked here, unlike pre-receive read-then-write.
            for ref_name in (binding['head_ref'], binding['target_ref']):
                direct_ref = self.run('rev-parse', '--symbolic-full-name', '--verify', ref_name).strip()
                require(direct_ref == ref_name, 'REF_TRANSACTION_REJECTED', 409)
            self.inspect(binding)
            final_check()
            send('commit\n');expect('commit: ok');process.stdin.close()
            require(process.wait(timeout=5)==0,'REF_TRANSACTION_REJECTED',409)
            require(self.run('rev-parse',binding['target_ref']).strip()==binding['candidate_oid'],'REF_TRANSACTION_UNKNOWN',503)
            return {'scope':'local-Git-component-only','old_oid':binding['base_sha'],'new_oid':binding['candidate_oid'],'head_oid':binding['head_sha'],
                    'tree_oid':binding['candidate_tree_oid'],'parents':binding['parents'],'signature_verified':True,'signer_policy_digest':self.signer_digest}
        except Exception:
            if process.poll() is None:
                try:
                    send('abort\n');expect('abort: ok');process.stdin.close();process.wait(timeout=5)
                except Exception:
                    if process.poll() is None:
                        process.terminate()
                        try:process.wait(timeout=2)
                        except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
            raise
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            for stream in [process.stdin,process.stdout,process.stderr]:
                if stream and not stream.closed:stream.close()
