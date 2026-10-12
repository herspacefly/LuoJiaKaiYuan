"""可选真实 Gitea 集成测试：创建临时账号与仓库，测试结束删除本次数据。"""
import base64
import os
import subprocess
import uuid
import pytest
from types import SimpleNamespace
from app.gitea import Gitea
from app.config import settings


@pytest.mark.skipif(os.environ.get('RUN_NATIVE_GIT') != '1', reason='需启动本地 Gitea 并设置 RUN_NATIVE_GIT=1')
def test_two_students_clone_push_branch_and_merge(tmp_path):
    git = Gitea()
    names = ['ljtest_' + uuid.uuid4().hex[:10] for _ in range(2)]
    password = 'Native!Test2026'
    people = [SimpleNamespace(username=name) for name in names]
    created = []
    try:
        for person in people:
            git.request('POST','/admin/users',json={'username': person.username, 'email': person.username+'@luojia.local', 'password': password, 'must_change_password':False})
            created.append(person.username)
        owner, teammate = people
        git.request('POST','/user/repos', actor=owner, json={'name':'collaboration', 'private':True, 'auto_init':True, 'default_branch':'main'})
        project = SimpleNamespace(gitea_owner=owner.username, repo='collaboration')
        endpoint = git.repo_path(project)
        git.request('PUT', endpoint+'/collaborators/'+teammate.username, json={'permission':'write'})
        auth = base64.b64encode(f'{owner.username}:{password}'.encode()).decode()
        common = ['git','-c','credential.helper=','-c','http.extraHeader=Authorization: Basic '+auth]
        def command(args, cwd):
            result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
            assert result.returncode == 0, result.stderr
            return result.stdout
        first, second = tmp_path/'first', tmp_path/'second'
        url = settings.gitea_url+'/'+owner.username+'/collaboration.git'
        command(common+['clone',url,str(first)],tmp_path)
        for folder, person in [(first,owner)]:
            command(['git','config','user.name',person.username],folder)
            command(['git','config','user.email',person.username+'@luojia.local'],folder)
        (first/'main.py').write_text('def total(items):\n    return sum(items)\n',encoding='utf-8')
        command(['git','add','main.py'],first)
        command(['git','commit','-m','Implement total'],first)
        command(common+['push','origin','main'],first)
        auth2=base64.b64encode(f'{teammate.username}:{password}'.encode()).decode()
        other=['git','-c','credential.helper=','-c','http.extraHeader=Authorization: Basic '+auth2]
        command(other+['clone',url,str(second)],tmp_path)
        command(['git','config','user.name',teammate.username],second)
        command(['git','config','user.email',teammate.username+'@luojia.local'],second)
        command(['git','checkout','-b','feature/readme'],second)
        with (second/'README.md').open('a',encoding='utf-8') as file:
            file.write('\nTeam contribution\n')
        command(['git','add','README.md'],second)
        command(['git','commit','-m','Document usage'],second)
        command(other+['push','origin','feature/readme'],second)
        pull=git.request('POST',endpoint+'/pulls',actor=teammate,json={'title':'Document usage','head':'feature/readme','base':'main','body':'真实双人 Git 集成测试'})
        git.request('POST',endpoint+f"/pulls/{pull['number']}/merge",actor=owner,json={'Do':'merge'})
        assert 'Team contribution' in git.file(project,'README.md')['text']
        branch=git.request('GET',endpoint+'/branches/main')
        assert len(branch['commit']['id'])==40
    finally:
        if created:
            try:
                git.request('DELETE',f'/repos/{created[0]}/collaboration')
            except Exception:
                pass
        for name in reversed(created):
            git.request('DELETE','/admin/users/'+name)
