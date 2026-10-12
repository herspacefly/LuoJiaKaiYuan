"""真实 Gitea + 隔离平台数据库验证 API 教学和网页 Git 操作，不修改示例课程。"""
import os
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db import Base, make_engine, get_db
from app.models import Job
from app.gitea import git
from app import api, jobs
from app.config import settings

pytestmark = pytest.mark.skipif(os.environ.get('RUN_NATIVE_GIT') != '1', reason='需启动真实 Gitea')


@pytest.mark.asyncio
async def test_real_platform_teaching_and_team_workflow(tmp_path, monkeypatch):
    engine = make_engine('sqlite:///' + str(tmp_path / 'platform.db'))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    def db_dependency():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = db_dependency
    monkeypatch.setattr(jobs, 'SessionLocal', factory)
    monkeypatch.setattr(settings, 'ai_base_url', '')
    monkeypatch.setattr(settings, 'ai_model', '')
    names = ['ljflow_' + uuid.uuid4().hex[:10] for _ in range(3)]
    password = 'Teaching!Test2026'
    created, repos, clients = [], [], []
    def check(response, expected=200):
        assert response.status_code == expected, response.text
        return response.json()
    try:
        with factory() as db:
            for name, role in zip(names, ('teacher', 'student', 'student')):
                api.create_user(db, api.UserIn(username=name, identity=name, name=name, role=role, password=password))
                db.commit()
                created.append(name)
        for name in names:
            client = TestClient(app)
            login = check(client.post('/api/v1/auth/login', json={'username': name, 'password': password}))
            client.headers['X-CSRF-Token'] = login['csrf']
            clients.append(client)
        teacher, student, teammate = clients
        course = check(teacher.post('/api/v1/courses', json={'name': '真实流程验证', 'code': names[0]}), 201)
        for name in names[1:]:
            check(teacher.post(f"/api/v1/courses/{course['id']}/members", json={'username': name}))
        assignment = check(teacher.post(f"/api/v1/courses/{course['id']}/assignments", json={'title': '求和', 'constraints': '不修改输入', 'max_score': 120}), 201)
        async def ready_workspace(assignment_id):
            workspace = check(student.post(f'/api/v1/assignments/{assignment_id}/workspaces'), 201)
            repos.append((names[1], workspace['project']['repo']))
            result = await jobs.process(workspace['job_id'])
            with factory() as db:
                job = db.get(Job, workspace['job_id'])
                job.status, job.result = 'completed', result
                db.commit()
            return workspace['project']
        project = await ready_workspace(assignment['id'])
        path = f"/api/v1/projects/{project['id']}"
        check(student.put(path+'/file', json={'path': 'main.py', 'content': 'def total(items):\n    return sum(items)  \n', 'message': '实现功能'}))
        submitted = check(student.post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': project['id']}), 201)
        blob = check(student.get(path+'/file?path=main.py'))
        check(student.put(path+'/file', json={'path': 'main.py', 'sha': blob['sha'], 'content': 'def changed():\n    return 0\n', 'message': '后续修改'}))
        frozen = check(teacher.get(path+f"/file?path=main.py&ref={submitted['commit_sha']}"))
        assert 'sum(items)' in frozen['text']
        assert teammate.get(path+'/file?path=main.py').status_code == 403
        report = await jobs.process(submitted['job_id'])
        assert report['static']['executed'] is False and report['static']['issues'][0]['category'] == 'style'
        reviewed = check(teacher.post(f"/api/v1/submissions/{submitted['id']}/review", json={'outcome': 'approved', 'score': 1}))
        assert reviewed['score'] == 120 and reviewed['commit_sha'] == submitted['commit_sha']
        assert check(student.get('/api/v1/dashboard'))['assignments'][0]['my_status'] == 'approved'

        team_assignment = check(teacher.post(f"/api/v1/courses/{course['id']}/assignments", json={'title': '小组实践', 'team': True}), 201)
        team = await ready_workspace(team_assignment['id'])
        path = f"/api/v1/projects/{team['id']}"
        check(student.post(path+'/members', json={'username': names[2]}))
        check(student.post(path+'/branches', json={'name': 'feature/square', 'source': 'main'}))
        check(teammate.put(path+'/file', json={'path': 'square.py', 'content': 'def square(value):\n    return value * value\n', 'message': '添加平方函数', 'branch': 'feature/square'}))
        comparison = check(student.get(path+'/compare?base=main&head=feature%2Fsquare'))
        assert comparison['commits']
        pull = check(teammate.post(path+'/pulls', json={'title': '添加平方函数', 'head': 'feature/square', 'base': 'main'}))
        check(student.post(path+f"/pulls/{pull['number']}/merge"))
        assert 'value * value' in check(student.get(path+'/file?path=square.py'))['text']
        issue = check(student.post(path+'/issues', json={'title': '完善边界说明', 'assignees': [names[2]]}))
        assert issue['assignees'][0]['login'] == names[2]
        check(teammate.patch(path+f"/issues/{issue['number']}", json={'state': 'closed'}))
        assert check(student.get(path+'/contributions'))['authors']
    finally:
        for client in clients:
            client.close()
        app.dependency_overrides.clear()
        engine.dispose()
        for owner, name in reversed(repos):
            git.request('DELETE', f'/repos/{owner}/{name}')
        for name in reversed(created):
            git.request('DELETE', '/admin/users/'+name)
