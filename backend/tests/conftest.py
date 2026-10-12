import base64
import copy
import asyncio
import hashlib
from urllib.parse import unquote
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db import Base, make_engine, get_db
from app.models import User, Job
from app import api, jobs
from app.gitea import git
from app.config import settings


class FakeGit:
    """协议测试用替身，仅在测试中使用；生产服务没有模拟 Git 回退。"""
    def __init__(self):
        self.users = {}
        self.repositories = {}
        self.serial = 0

    def request(self, method, path, *, actor=None, json=None, params=None, basic=None):
        if path == '/version':
            return {'version': 'test'}
        if path == '/admin/users' and method == 'POST':
            if json['username'] in self.users:
                raise HTTPException(409, 'exists')
            person = {'id': len(self.users) + 1, 'username': json['username'], 'email': json['email'], 'password': json['password']}
            self.users[json['username']] = person
            return person
        if path.startswith('/admin/users/'):
            username = path.split('/')[-1]
            if method == 'DELETE':
                self.users.pop(username, None)
            elif method == 'PATCH':
                self.users[username].update(json)
            return None
        if path == '/user' and basic:
            user = self.users.get(basic[0])
            if not user or user['password'] != basic[1]:
                raise HTTPException(401, '账号或密码不正确')
            return user
        if path == '/user/repos':
            key = (actor.username, json['name'])
            if key in self.repositories:
                raise HTTPException(409, 'exists')
            repo = {'files': {'README.md': '# Project'}, 'versions': {}, 'branches': {}, 'private': json.get('private', True), 'description': json.get('description', '')}
            self.repositories[key] = repo
            if json.get('auto_init', True):
                self.snapshot(repo)
            return {'name': json['name']}
        parts = path.split('/')
        if len(parts) == 4 and parts[1] == 'repos':
            repo = self.repositories.get((parts[2], parts[3]))
            if not repo:
                raise HTTPException(404, 'not found')
            if method == 'PATCH':
                repo.update(json)
            if method == 'DELETE':
                self.repositories.pop((parts[2], parts[3]))
            return {'name': parts[3], 'private': repo['private'], 'description': repo['description'], 'stars_count': 0, 'forks_count': 0}
        if len(parts) >= 5 and parts[1] == 'repos':
            repo = self.repositories[(parts[2], parts[3])]
            section = parts[4]
            ref = unquote(parts[-1])
            if section == 'hooks':
                return [] if method == 'GET' else {'id': 1}
            if section == 'collaborators':
                return None
            if section == 'branches':
                if method == 'POST':
                    repo['branches'][json['new_branch_name']] = repo['branches'][json['old_ref_name']]
                    return {'name': json['new_branch_name']}
                if len(parts) == 5:
                    return [{'name': name, 'commit': {'id': sha}} for name, sha in repo['branches'].items()]
                if ref not in repo['branches']:
                    raise HTTPException(404, 'branch not found')
                return {'commit': {'id': repo['branches'][ref]}}
            if section == 'git' and parts[5] == 'commits':
                resolved = repo['branches'].get(ref, ref)
                contents = repr(sorted(repo['versions'][resolved].items())).encode()
                return {'sha': resolved, 'tree': {'sha': hashlib.sha1(contents).hexdigest()}}
            if section == 'git' and parts[5] == 'trees':
                files = repo['versions'][repo['branches'].get(ref, ref)]
                return {'tree': [{'path': name, 'type': 'blob', 'sha': hashlib.sha1(text.encode()).hexdigest()} for name, text in files.items()]}
            if section == 'contents':
                name = unquote('/'.join(parts[5:]))
                branch = (json or {}).get('branch', 'main')
                if method == 'GET':
                    version = (params or {}).get('ref', 'main')
                    files = repo['versions'][repo['branches'].get(version, version)]
                    if name not in files:
                        raise HTTPException(404, 'file not found')
                    text = files[name]
                    return {'sha': hashlib.sha1(text.encode()).hexdigest(), 'content': base64.b64encode(text.encode()).decode(), 'size': len(text.encode()), 'name': name}
                current = repo['versions'][repo['branches'][branch]]
                existing = current.get(name)
                if method == 'PUT' and (existing is None or json.get('sha') != hashlib.sha1(existing.encode()).hexdigest()):
                    raise HTTPException(409, 'stale sha')
                if method == 'POST' and existing is not None:
                    raise HTTPException(409, 'file exists')
                updated = {**current, name: base64.b64decode(json['content']).decode()}
                sha = self.snapshot(repo, updated, branch)
                return {'commit': {'sha': sha}}
        raise AssertionError((method, path))

    def snapshot(self, repo, files=None, branch='main'):
        self.serial += 1
        sha = hashlib.sha1(str(self.serial).encode()).hexdigest()
        repo['versions'][sha] = copy.deepcopy(files or repo['files'])
        repo['branches'][branch] = sha
        return sha


@pytest.fixture
def service(tmp_path, monkeypatch):
    engine = make_engine('sqlite:///' + str(tmp_path / 'test.db'))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    def db_dependency():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = db_dependency
    monkeypatch.setattr(jobs, 'SessionLocal', factory)
    monkeypatch.setattr(api, 'SessionLocal', factory)
    fake = FakeGit()
    monkeypatch.setattr(git, 'request', fake.request)
    monkeypatch.setattr(settings, 'ai_base_url', '')
    monkeypatch.setattr(settings, 'ai_model', '')
    monkeypatch.setattr(settings, 'ai_api_key', '')
    monkeypatch.setattr(settings, 'ai_mode', 'development')
    secret_path = tmp_path / 'hook-secret'
    secret_path.write_text('test-secret')
    monkeypatch.setattr(settings, 'gitea_webhook_secret_file', str(secret_path))
    with factory() as db:
        for username, role in [('teacher', 'teacher'), ('ta', 'ta'), ('student', 'student'), ('other', 'student'), ('admin', 'admin')]:
            data = api.UserIn(username=username, role=role, name=username, identity=username, password='Password!2026')
            api.create_user(db, data)
        db.commit()
    def client(username):
        instance = TestClient(app)
        response = instance.post('/api/v1/auth/login', json={'username': username, 'password': 'Password!2026'})
        assert response.status_code == 200, response.text
        instance.headers['X-CSRF-Token'] = response.json()['csrf']
        return instance
    def ready_workspace(instance, assignment_id):
        response = instance.post(f'/api/v1/assignments/{assignment_id}/workspaces')
        assert response.status_code == 201, response.text
        data = response.json()
        result = asyncio.run(jobs.process(data['job_id']))
        with factory() as db:
            job = db.get(Job, data['job_id'])
            job.status, job.result = 'completed', result
            db.commit()
        return data
    yield {'client': client, 'db': factory, 'git': fake, 'ready_workspace': ready_workspace}
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def classroom(service):
    teacher = service['client']('teacher')
    course = teacher.post('/api/v1/courses', json={'name': '编程', 'code': 'CS101'}).json()
    for username in ('ta', 'student', 'other'):
        response = teacher.post(f"/api/v1/courses/{course['id']}/members", json={'username': username, 'role': 'ta' if username == 'ta' else 'student'})
        assert response.status_code == 200, response.text
    assignment = teacher.post(f"/api/v1/courses/{course['id']}/assignments", json={'title': '求和', 'description': '返回列表之和', 'languages': ['python']}).json()
    student = service['client']('student')
    workspace = service['ready_workspace'](student, assignment['id'])
    project = workspace['project']
    response = student.put(f"/api/v1/projects/{project['id']}/file", json={'path': 'main.py', 'content': 'def total(items):\n    value = 0\n    for item in items:\n        value += item\n    return value\n', 'message': '实现求和'})
    assert response.status_code == 200, response.text
    return {**service, 'teacher': teacher, 'student': student, 'course': course, 'assignment': assignment, 'project': project}
