"""Only fixed, locally generated README objects. No repository scripts execute."""
import os,subprocess,tempfile
from pathlib import Path
from c08.git_component import GitComponentAdapter

class GitFixture:
    def __init__(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='c08-git-component-');self.path=Path(self.tmp.name);self.repo=self.path/'fixed.git';self.key=self.path/'signing-key';self.signers=self.path/'allowed_signers';self.hooks=self.path/'empty-hooks';self.hooks.mkdir(mode=0o700)
        self.env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'C08 fixed fixture','GIT_AUTHOR_EMAIL':'c08@example.invalid','GIT_COMMITTER_NAME':'C08 fixed fixture','GIT_COMMITTER_EMAIL':'c08@example.invalid','GIT_AUTHOR_DATE':'2026-11-17T00:00:00+0000','GIT_COMMITTER_DATE':'2026-11-17T00:00:00+0000'}
        subprocess.run(['/usr/bin/git','init','--bare','--quiet',str(self.repo)],capture_output=True,check=True,env=self.env)
        subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-f',str(self.key)],capture_output=True,check=True)
        self.signers.write_text('c08-component '+self.key.with_suffix('.pub').read_text());self.signers.chmod(0o600)
        self.base_tree=self.tree(b'C08 reviewed harmless baseline.\n');self.base=self.commit(self.base_tree,[],False,'fixed baseline')
        self.head_tree=self.tree(b'C08 reviewed harmless candidate.\n');self.head=self.commit(self.head_tree,[self.base],False,'fixed feature')
        self.candidate=self.commit(self.head_tree,[self.base],True,'fixed signed squash')
        self.git('update-ref','refs/heads/main',self.base);self.git('update-ref','refs/heads/feature',self.head)
        self.adapter=GitComponentAdapter(self.repo,self.signers,self.hooks)
    def git(self,*args,input=None,check=True):
        result=subprocess.run(['/usr/bin/git','--git-dir='+str(self.repo),'-c','core.hooksPath='+str(self.hooks),'-c','gpg.format=ssh','-c','gpg.ssh.program=/usr/bin/ssh-keygen','-c','user.signingkey='+str(self.key),*args],input=input,capture_output=True,env=self.env,timeout=10)
        if check and result.returncode:raise RuntimeError('FIXED_GIT_FIXTURE_COMMAND_FAILED')
        return result.stdout.decode().strip() if check else result
    def tree(self,content):
        blob=self.git('hash-object','-w','--stdin',input=content)
        return self.git('mktree',input=('100644 blob '+blob+'\tREADME.md\n').encode())
    def commit(self,tree,parents,signed,message):
        args=['commit-tree',tree]
        for parent in parents:args+=['-p',parent]
        if signed:args+=['-S']
        return self.git(*args,input=(message+'\n').encode())
    def binding(self):return {'head_sha':self.head,'base_sha':self.base,'candidate_oid':self.candidate,'candidate_tree_oid':self.head_tree,'parents':[self.base],'target_ref':'refs/heads/main','head_ref':'refs/heads/feature'}
    def close(self):self.tmp.cleanup()
