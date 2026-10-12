import asyncio
import copy
import importlib.util
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from sqlalchemy import select
from alembic.migration import MigrationContext
from alembic.operations import Operations
from app.main import app
from app import jobs, snapshots
from app.models import Job, Project, Workspace, Submission, Review
from app.db import make_engine


def checked(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def fake_copy(room, monkeypatch):
    def copy_tree(source, sha, destination, actor, branch='main'):
        source_repo = room['git'].repositories[(source.gitea_owner, source.repo)]
        destination_repo = room['git'].repositories[(destination.gitea_owner, destination.repo)]
        return room['git'].snapshot(destination_repo, copy.deepcopy(source_repo['versions'][sha]), branch)
    monkeypatch.setattr(snapshots, 'copy_tree', copy_tree)


def submit(room):
    return checked(room['student'].post(f"/api/v1/assignments/{room['assignment']['id']}/submissions",
        json={'project_id': room['project']['id']}), 201)


def public_project(room):
    project = checked(room['student'].post('/api/v1/open/projects', json={'name': '校园项目', 'repo': 'campus', 'category': '社团'}), 201)
    checked(room['student'].post(f"/api/v1/open/projects/{project['id']}/publish", json={'published': True, 'summary': '公开作品'}))
    return project


def test_workspace_isolation_and_private_lists(classroom):
    room = classroom
    assert room['student'].get('/api/v1/projects').json() == []
    assert room['student'].get('/api/v1/open/mine').json() == []
    assert TestClient(app).get('/api/v1/open/projects').json() == []
    pid = room['project']['id']
    assert TestClient(app).get(f'/api/v1/open/projects/{pid}').status_code == 404
    assert room['client']('other').get(f"/api/v1/assignments/{room['assignment']['id']}/workspaces").json() == []
    assert room['student'].post(f'/api/v1/projects/{pid}/members', json={'username': 'other'}).status_code == 400
    assert room['student'].post('/api/v1/projects', json={'name': 'legacy', 'repo': 'legacy', 'course_id': room['course']['id']}).status_code == 403
    assignment = checked(room['teacher'].post(f"/api/v1/courses/{room['course']['id']}/assignments", json={'title': '不同题目'}), 201)
    assert room['student'].post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': pid}).status_code == 400
    second = room['ready_workspace'](room['student'], assignment['id'])
    assert second['project_id'] != pid
    assert room['student'].get(f"/api/v1/projects/{second['project_id']}/file?path=main.py").status_code == 404
    template = checked(room['teacher'].post('/api/v1/projects', json={'name': '教师模板', 'repo': 'template', 'course_id': room['course']['id']}), 201)
    assert checked(room['teacher'].get(f"/api/v1/courses/{room['course']['id']}/templates"))[0]['id'] == template['id']
    assert room['student'].get(f"/api/v1/courses/{room['course']['id']}/templates").status_code == 403


@pytest.mark.asyncio
async def test_publication_resumes_fixed_tree_without_grades(classroom, monkeypatch):
    room = classroom
    fake_copy(room, monkeypatch)
    submitted = submit(room)
    checked(room['teacher'].post(f"/api/v1/submissions/{submitted['id']}/review", json={'outcome': 'approved', 'reason': '功能达标'}))
    source = checked(room['student'].get(f"/api/v1/projects/{room['project']['id']}/file?path=main.py"))
    checked(room['student'].put(f"/api/v1/projects/{room['project']['id']}/file", json={'path': 'main.py', 'sha': source['sha'], 'content': 'print("new")', 'message': '后来修改'}))
    job = checked(room['student'].post(f"/api/v1/submissions/{submitted['id']}/publish", json={'name': '独立作品', 'repo': 'published-version'}), 202)
    # Simulate an interrupted API process; the persistent worker must recover the task.
    with room['db']() as db:
        db.get(Job, job['id']).status = 'running'
        db.commit()
    stop = asyncio.Event()
    task = asyncio.create_task(jobs.worker(stop))
    try:
        for _ in range(100):
            await asyncio.sleep(.05)
            with room['db']() as db:
                saved = db.get(Job, job['id'])
                if saved.status == 'completed':
                    break
        assert saved.status == 'completed', saved.error
    finally:
        stop.set()
        await task
    pid = saved.result['project_id']
    guest = TestClient(app)
    listing = checked(guest.get('/api/v1/open/projects'))
    assert [x['id'] for x in listing] == [pid]
    assert not {'identity', 'course_id', 'owner_id', 'score', 'feedback'} & listing[0].keys()
    copied = checked(guest.get(f'/api/v1/open/projects/{pid}/file?path=main.py'))
    assert copied['text'] == source['text']
    assert guest.get(f"/api/v1/submissions/{submitted['id']}").status_code == 401
    assert guest.get(f"/api/v1/open/projects/{room['project']['id']}/file?path=main.py").status_code == 404
    assert checked(room['student'].get(f"/api/v1/submissions/{submitted['id']}"))['score'] == 100


def test_publication_requires_author_or_team_leader_but_no_grade_gate(classroom):
    room = classroom
    row = submit(room)
    data = {'name': '发布', 'repo': 'snapshot'}
    assert row['score'] is None
    assert room['teacher'].post(f"/api/v1/submissions/{row['id']}/publish", json=data).status_code == 403
    assert room['client']('other').post(f"/api/v1/submissions/{row['id']}/publish", json=data).status_code == 403
    assert room['student'].post(f"/api/v1/submissions/{row['id']}/publish", json=data).status_code == 202


def test_discussion_permissions_answers_lock_and_persistence(classroom):
    room = classroom
    p = public_project(room)
    root = f"/api/v1/open/projects/{p['id']}/discussions"
    other, guest = room['client']('other'), TestClient(app)
    topic = checked(other.post(root, json={'title': '如何开始？', 'body': '请教一下', 'category': '问题'}), 201)
    topic_path = root + '/' + str(topic['id'])
    answer = checked(room['student'].post(topic_path + '/replies', json={'body': '查看 README'}), 201)['replies'][0]
    assert room['teacher'].put(topic_path, json={'title': '改写他人', 'body': 'x'}).status_code == 403
    assert other.patch(topic_path, json={'locked': True}).status_code == 403
    checked(other.patch(topic_path, json={'answer_id': answer['id']}))
    checked(other.put(topic_path, json={'title': '问题已更新', 'body': '谢谢', 'category': '问题'}))
    checked(room['student'].patch(topic_path, json={'locked': True}))
    assert other.post(topic_path + '/replies', json={'body': '新回复'}).status_code == 409
    assert other.put(topic_path + '/replies/' + str(answer['id']), json={'body': '冒充别人'}).status_code == 403
    public = checked(guest.get(root))[0]
    assert public['locked'] and public['answer_id'] == answer['id'] and public['title'] == '问题已更新'
    assert 'author_id' not in public and 'author_id' not in public['replies'][0]
    assert guest.post(root, json={'title': '匿名', 'body': 'x'}).status_code == 401


def test_workflow_validation_persistence_and_no_executor(classroom):
    p = public_project(classroom)
    root = f"/api/v1/open/projects/{p['id']}"
    student, other = classroom['student'], classroom['client']('other')
    valid = 'name: 语法检查\non: [push]\njobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python -m compileall .\n'
    data = {'path': '.gitea/workflows/python.yml', 'content': valid, 'enabled': True}
    assert student.post('/api/v1/open/workflow-validate', json={**data, 'content': 'jobs: ['}).status_code == 422
    assert student.post('/api/v1/open/workflow-validate', json={**data, 'content': 'name: no-jobs'}).status_code == 422
    workflow = checked(student.put(root + '/workflows', json=data))
    assert other.put(root + '/workflows', json=data).status_code == 403
    checked(student.patch(root + f"/workflows/{workflow['id']}", json={'enabled': False}))
    restored = checked(TestClient(app).get(root + '/workflows'))
    assert restored['executor_available'] is False and restored['runs'] == []
    assert restored['workflows'][0]['enabled'] is False
    assert student.post(root + f"/workflows/{workflow['id']}/run").status_code == 503
    saved = checked(TestClient(app).get(root + '/file?path=.gitea/workflows/python.yml'))
    assert saved['text'] == valid
    checked(student.put(root + '/file', json={'path': '.gitea/workflows/imported.yml', 'content': valid, 'message': '从 Git 导入工作流'}))
    indexed = checked(TestClient(app).get(root + '/workflows'))['workflows']
    assert next(x for x in indexed if x['path'].endswith('imported.yml'))['enabled'] is False


def test_public_profile_and_csrf_do_not_expose_course_records(classroom):
    public_project(classroom)
    checked(classroom['student'].put('/api/v1/open/profile', json={'display_name': '校园开发者', 'bio': '一起写代码'}))
    profile = checked(TestClient(app).get('/api/v1/open/profiles/student'))
    assert set(profile) == {'username', 'display_name', 'bio', 'projects'}
    assert len(profile['projects']) == 1 and profile['display_name'] == '校园开发者'
    assert 'identity' not in str(profile) and 'course_id' not in str(profile)
    classroom['student'].headers['X-CSRF-Token'] = 'wrong'
    assert classroom['student'].put('/api/v1/open/profile', json={}).status_code == 403


def test_deleted_repository_id_cannot_target_a_new_project(classroom):
    p = public_project(classroom)
    checked(classroom['student'].delete(f"/api/v1/open/projects/{p['id']}"))
    new = checked(classroom['student'].post('/api/v1/open/projects', json={'name': '新项目', 'repo': 'next-project'}), 201)
    assert new['id'] > p['id']
    assert classroom['student'].get(f"/api/v1/open/projects/{p['id']}").status_code == 404


def test_group_publication_is_leader_only_even_when_member_authored(classroom):
    room = classroom
    assignment = checked(room['teacher'].post(f"/api/v1/courses/{room['course']['id']}/assignments", json={'title': '小组项目', 'team': True}), 201)
    workspace = room['ready_workspace'](room['student'], assignment['id'])
    pid = workspace['project_id']
    checked(room['student'].post(f'/api/v1/projects/{pid}/members', json={'username': 'other'}))
    other = room['client']('other')
    checked(other.put(f'/api/v1/projects/{pid}/file', json={'path': 'main.py', 'content': 'print(1)', 'message': '成员提交'}))
    submitted = checked(other.post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': pid}), 201)
    path = f"/api/v1/submissions/{submitted['id']}/publish"
    data = {'name': '小组成果', 'repo': 'team-publication'}
    assert other.post(path, json=data).status_code == 403
    assert room['student'].post(path, json=data).status_code == 202


@pytest.mark.asyncio
async def test_same_named_native_repository_is_not_adopted(classroom):
    room = classroom
    row = submit(room)
    actor = type('Actor', (), {'username': 'student'})()
    room['git'].request('POST', '/user/repos', actor=actor, json={'name': 'occupied', 'description': '已有独立数据'})
    job = checked(room['student'].post(f"/api/v1/submissions/{row['id']}/publish", json={'name': '目标', 'repo': 'occupied'}), 202)
    with pytest.raises(HTTPException) as exc:
        await jobs.process(job['id'])
    assert exc.value.status_code == 409
    assert room['git'].repositories[('student', 'occupied')]['description'] == '已有独立数据'


def test_schema_migration_preserves_historical_rows_and_foreign_keys(tmp_path):
    engine = make_engine('sqlite:///' + str(tmp_path / 'legacy.db'))
    def load(name):
        path = Path(__file__).parents[1] / 'alembic' / 'versions' / name
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    with engine.begin() as db:
        with Operations.context(MigrationContext.configure(db)):
            load('0001_initial.py').upgrade()
        db.exec_driver_sql("INSERT INTO users VALUES (1,'learner','PRIVATE-ID','姓名','e','student',1,1,'2026-01-01')")
        db.exec_driver_sql("INSERT INTO courses VALUES (1,'旧课程','OLD','',1,'2026-01-01')")
        db.exec_driver_sql("INSERT INTO projects VALUES (1,'旧仓库','legacy','learner',1,1,'','[]',1,'2026-01-01')")
        # Keep an actual referencing row, so SQLite table rebuilding would fail with foreign keys enabled.
        db.exec_driver_sql("INSERT INTO project_members VALUES (1,1,1,'read')")
        with Operations.context(MigrationContext.configure(db)):
            load('0002_coursework_open.py').upgrade()
        assert db.exec_driver_sql('SELECT id,purpose,published FROM projects').first() == (1,'coursework',0)
        assert db.exec_driver_sql('SELECT project_id FROM project_members').scalar() == 1
        assert db.exec_driver_sql('PRAGMA foreign_key_check').fetchall() == []
    engine.dispose()
