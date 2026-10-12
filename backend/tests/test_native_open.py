"""Real Gitea acceptance, using disposable accounts and a separate platform DB."""
import asyncio
import os
import subprocess
import uuid
import base64
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db import Base, make_engine, get_db
from app.models import Job, Project, Submission, Review, Workspace, User
from app.gitea import git
from app import api, jobs, coursework, db as database
from app.config import settings

pytestmark = pytest.mark.skipif(os.environ.get('RUN_NATIVE_GIT') != '1', reason='需启动真实 Gitea')


@pytest.mark.asyncio
async def test_real_snapshot_public_clone_fork_releases_discussions_workflow_migration(tmp_path, monkeypatch):
    engine = make_engine('sqlite:///' + str(tmp_path / 'platform.db'))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    def dependency():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = dependency
    monkeypatch.setattr(jobs, 'SessionLocal', factory)
    monkeypatch.setattr(database, 'SessionLocal', factory)
    monkeypatch.setattr(api, 'SessionLocal', factory)
    monkeypatch.setattr(settings, 'ai_base_url', '')
    monkeypatch.setattr(settings, 'ai_model', '')
    names = ['ljopen_' + uuid.uuid4().hex[:9] for _ in range(3)]
    created, clients, extra_repos = [], [], []
    def check(response, status=200):
        assert response.status_code == status, response.text
        return response.json()
    async def complete(job_id):
        result = await jobs.process(job_id)
        with factory() as db:
            job = db.get(Job, job_id)
            job.result, job.status = result, 'completed'
            db.commit()
        return result
    try:
        with factory() as db:
            for name, role in zip(names, ('teacher', 'student', 'student')):
                api.create_user(db, api.UserIn(username=name, identity=name + '-PRIVATE', name='不公开的实名', role=role, password='Open!Test2026'))
                db.commit()
                created.append(name)
        for name in names:
            client = TestClient(app)
            logged = check(client.post('/api/v1/auth/login', json={'username': name, 'password': 'Open!Test2026'}))
            client.headers['X-CSRF-Token'] = logged['csrf']
            clients.append(client)
        teacher, student, other = clients
        guest = TestClient(app)
        course = check(teacher.post('/api/v1/courses', json={'name': '迁移验收课程', 'code': names[0]}), 201)
        for name in names[1:]:
            check(teacher.post(f"/api/v1/courses/{course['id']}/members", json={'username': name}))
        assignments = [check(teacher.post(f"/api/v1/courses/{course['id']}/assignments", json={'title': title, 'languages': ['python']}), 201) for title in ('历史题一', '历史题二', '新作业')]
        # Populate genuine legacy data: one native repository reused by two assignments.
        actor = type('Actor', (), {'username': names[1]})()
        git.request('POST', '/user/repos', actor=actor, json={'name': 'legacy', 'private': True, 'auto_init': True, 'default_branch': 'main'})
        extra_repos.append((names[1], 'legacy'))
        with factory() as db:
            person = db.scalar(select(User).where(User.username == names[1]))
            source = Project(name='共享旧仓库', repo='legacy', gitea_owner=names[1], owner_id=person.id, course_id=course['id'], purpose='coursework')
            db.add(source)
            db.commit()
        shas = []
        for index in (1, 2):
            endpoint = '/api/v1/projects/' + str(source.id)
            old = check(student.get(endpoint + '/file?path=main.py')) if index == 2 else None
            saved = check(student.put(endpoint + '/file', json={'path': 'main.py', 'sha': old['sha'] if old else None,
                'content': f'def answer():\n    return {index}\n', 'message': f'版本 {index}'}))
            shas.append(saved['commit']['sha'])
            with factory() as db:
                row = Submission(assignment_id=assignments[index - 1]['id'], project_id=source.id, author_id=person.id,
                    commit_sha=shas[-1], score=100, status='approved', feedback=f'原始反馈 {index}')
                db.add(row)
                db.flush()
                db.add(Review(submission_id=row.id, reviewer_id=course['owner_id'], outcome='approved', score=100, reason='原始人工记录'))
                db.commit()
        with factory() as db:
            before = [(x.id, x.project_id, x.commit_sha, x.score, x.feedback) for x in db.scalars(select(Submission))]
        coursework.migrate_workspaces()
        with factory() as db:
            pending = list(db.scalars(select(Job).where(Job.kind == 'workspace_init')))
        for job in pending:
            await complete(job.id)
        with factory() as db:
            after = [(x.id, x.project_id, x.commit_sha, x.score, x.feedback) for x in db.scalars(select(Submission))]
            assert after == before
            assert db.scalar(select(Review).where(Review.submission_id == before[0][0])).reason == '原始人工记录'
        for index, assignment in enumerate(assignments[:2]):
            workspace = check(student.get(f"/api/v1/assignments/{assignment['id']}/workspaces"))[0]
            frozen = check(student.get(f"/api/v1/projects/{workspace['project_id']}/file?path=main.py"))
            assert f'return {index + 1}' in frozen['text']
        assert len({x.payload['project_id'] for x in pending}) == 2
        coursework.migrate_workspaces()
        with factory() as db:
            assert len(list(db.scalars(select(Workspace)))) == 2
        # New coursework starts directly from its own private workspace.
        assignment = assignments[2]
        workspace = check(student.post(f"/api/v1/assignments/{assignment['id']}/workspaces"), 201)
        await complete(workspace['job_id'])
        private = '/api/v1/projects/' + str(workspace['project_id'])
        check(student.put(private + '/file', json={'path': 'main.py', 'content': 'def total(items):\n    return sum(items)  \n', 'message': '提交功能'}))
        # Include binary content; snapshots copy Git objects, not decoded source text.
        native = '/repos/' + names[1] + '/' + workspace['project']['repo']
        binary = b'\x00\xff\x01campus\x00'
        check(student.post(private + '/upload', data={'path': 'asset.bin', 'branch': 'main'}, files={'file': ('asset.bin', binary, 'application/octet-stream')}))
        submitted = check(student.post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': workspace['project_id']}), 201)
        check(teacher.post(f"/api/v1/submissions/{submitted['id']}/review", json={'outcome': 'approved', 'score': 2, 'reason': '功能达标'}))
        old = check(student.get(private + '/file?path=main.py'))
        check(student.put(private + '/file', json={'path': 'main.py', 'sha': old['sha'], 'content': 'print("later")', 'message': '提交后的编辑'}))
        job = check(student.post(f"/api/v1/submissions/{submitted['id']}/publish", json={'name': '公开快照', 'repo': 'open-snapshot', 'category': '作业成果'}), 202)
        published = await complete(job['id'])
        replayed = await complete(job['id'])
        assert replayed['commit_sha'] == published['commit_sha']
        root = '/api/v1/open/projects/' + str(published['project_id'])
        public = check(guest.get(root))
        assert not {'identity', 'course_id', 'owner_id', 'score', 'feedback'} & public.keys()
        assert 'sum(items)' in check(guest.get(root + '/file?path=main.py'))['text']
        assert guest.get('/api/v1/open/projects/' + str(workspace['project_id'])).status_code == 404
        assert check(student.get('/api/v1/submissions/' + str(submitted['id'])))['score'] == 100
        environment = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_CONFIG_COUNT': '2', 'GIT_CONFIG_KEY_0': 'credential.helper', 'GIT_CONFIG_VALUE_0': '', 'GIT_CONFIG_KEY_1': 'http.proxy', 'GIT_CONFIG_VALUE_1': ''}
        executable = 'E:/Software_after2026/Git/cmd/git.exe' if os.name == 'nt' else 'git'
        def run(*arguments, success=True):
            result = subprocess.run([executable, *arguments], env=environment, cwd=tmp_path, capture_output=True, text=True, timeout=60)
            assert (result.returncode == 0) == success, result.stderr
            return result.stdout.strip()
        run('clone', public['clone_url'], 'public-clone')
        assert (tmp_path / 'public-clone' / 'asset.bin').read_bytes() == binary
        assert run('-C', 'public-clone', 'rev-list', '--count', 'HEAD') == '1'
        run('ls-remote', workspace['project']['clone_url'], success=False)
        archive = guest.get(root + '/archive')
        assert archive.status_code == 200 and archive.content.startswith(b'PK')
        # Canonical native Star and Fork; the fork stays private until explicit publish.
        check(other.put(root + '/star'))
        assert len(check(other.get('/api/v1/open/stars'))) == 1
        fork = check(other.post(root + '/fork', json={'name': '我的派生', 'repo': 'private-fork'}), 201)
        assert fork['published'] is False
        assert git.request('GET', '/repos/' + names[2] + '/private-fork')['private'] is True
        assert guest.get('/api/v1/open/projects/' + str(fork['id'])).status_code == 404
        run('ls-remote', fork['clone_url'], success=False)
        fork_root = '/api/v1/open/projects/' + str(fork['id'])
        private_release = check(other.post(fork_root + '/releases', json={'tag_name': 'private-v1', 'name': '私有版本', 'draft': False}), 201)
        private_asset = check(other.post(fork_root + f"/releases/{private_release['id']}/assets", files={'file': ('private.bin', binary, 'application/octet-stream')}))
        private_download = fork_root + f"/releases/{private_release['id']}/assets/{private_asset['id']}/download"
        downloaded = other.get(private_download)
        assert downloaded.status_code == 200, downloaded.text
        assert downloaded.content == binary
        assert guest.get(private_download).status_code == 404
        # Release is fixed, draft is hidden, binary attachment download is exact.
        release = check(student.post(root + '/releases', json={'tag_name': 'v1.0', 'name': '版本一', 'draft': True, 'target_commitish': published['commit_sha']}), 201)
        assert check(guest.get(root + '/releases')) == []
        attachment = check(student.post(root + f"/releases/{release['id']}/assets", files={'file': ('演示附件.bin', binary, 'application/octet-stream')}))
        asset_url = root + f"/releases/{release['id']}/assets/{attachment['id']}/download"
        assert guest.get(asset_url).status_code == 404
        check(student.patch(root + f"/releases/{release['id']}", json={'name': '版本一', 'body': '正式版本', 'draft': False}))
        assert guest.get(asset_url).content == binary
        assert 'v1.0' == check(guest.get(root + '/releases'))[0]['tag_name']
        # Anonymous/community permissions and persisted YAML with no simulated run.
        topic = check(other.post(root + '/discussions', json={'title': '使用问题', 'category': '问题', 'body': '如何运行？'}), 201)
        replied = check(student.post(root + f"/discussions/{topic['id']}/replies", json={'body': '见 README'}), 201)
        check(other.patch(root + f"/discussions/{topic['id']}", json={'answer_id': replied['replies'][0]['id']}))
        check(student.patch(root + f"/discussions/{topic['id']}", json={'locked': True}))
        assert other.post(root + f"/discussions/{topic['id']}/replies", json={'body': 'x'}).status_code == 409
        yaml = 'name: 检查\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python -m compileall .\n'
        workflow = check(student.put(root + '/workflows', json={'path': '.gitea/workflows/check.yml', 'content': yaml, 'enabled': True}))
        assert student.post(root + f"/workflows/{workflow['id']}/run").status_code == 503
        # New request/database sessions reproduce persisted state; worker restart covered separately.
        renewed = TestClient(app)
        assert check(renewed.get(root + '/discussions'))[0]['locked'] is True
        state = check(renewed.get(root + '/workflows'))
        assert state['workflows'][0]['enabled'] and state['runs'] == [] and state['executor_available'] is False
        assert check(renewed.get(root + '/file?path=.gitea/workflows/check.yml'))['text'] == yaml
        imported = check(student.post(f"/api/v1/workspaces/{workspace['id']}/import", json={'project_id': source.id, 'ref': shas[0]}))
        restored = await complete(imported['id'])
        repeated = await complete(imported['id'])
        assert restored['commit_sha'] == repeated['commit_sha']
        assert 'return 1' in check(student.get(private + '/file?path=main.py&ref=' + restored['branch']))['text']
        resubmitted = check(student.post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': workspace['project_id']}), 201)
        assert resubmitted['commit_sha'] != submitted['commit_sha']
        assert 'later' in check(student.get(private + '/file?path=main.py'))['text']
        assert 'sum(items)' in check(guest.get(root + '/file?path=main.py'))['text']
    finally:
        with factory() as db:
            repositories = [(x.gitea_owner, x.repo) for x in db.scalars(select(Project))]
        for owner, repo in reversed(list(dict.fromkeys(extra_repos + repositories))):
            try:
                git.request('DELETE', '/repos/' + owner + '/' + repo)
            except Exception:
                pass
        for name in reversed(created):
            git.request('DELETE', '/admin/users/' + name)
        for client in clients:
            client.close()
        app.dependency_overrides.clear()
        engine.dispose()
