import hashlib
import hmac
import json
import pytest
from app import jobs
from app.models import Submission, Job, Audit
from sqlalchemy import select


def submit(room):
    result = room['student'].post(f"/api/v1/assignments/{room['assignment']['id']}/submissions", json={'project_id': room['project']['id']})
    assert result.status_code == 201, result.text
    return result.json()


def test_freeze_and_review_full_score(classroom):
    room = classroom
    row = submit(room)
    pid = room['project']['id']
    file = room['student'].get(f'/api/v1/projects/{pid}/file?path=main.py').json()
    result = room['student'].put(f'/api/v1/projects/{pid}/file', json={'path': 'main.py', 'sha': file['sha'], 'content': 'print(123)', 'message': '继续修改'})
    assert result.status_code == 200
    frozen = room['teacher'].get(f"/api/v1/projects/{pid}/file?path=main.py&ref={row['commit_sha']}")
    assert frozen.json()['text'].startswith('def total')
    reviewed = room['teacher'].post(f"/api/v1/submissions/{row['id']}/review", json={'outcome': 'approved', 'score': 1, 'reason': '达标'})
    assert reviewed.json()['score'] == 100
    assert reviewed.json()['commit_sha'] == row['commit_sha']
    assert room['teacher'].get('/api/v1/dashboard').json()['grade_distribution'][-1]['value'] == 1
    progress = room['student'].get('/api/v1/dashboard').json()['assignments'][0]
    assert progress['my_status'] == 'approved' and progress['pending'] == 0


def test_cross_student_permissions_and_published_readonly(classroom):
    row = submit(classroom)
    other = classroom['client']('other')
    pid = classroom['project']['id']
    assert other.get(f'/api/v1/projects/{pid}').status_code == 403
    assert other.get(f"/api/v1/submissions/{row['id']}").status_code == 403
    assert other.post(f"/api/v1/submissions/{row['id']}/review", json={'outcome': 'approved'}).status_code == 403
    assert other.get(f"/api/v1/assignments/{classroom['assignment']['id']}/integrity").status_code == 403
    assert classroom['student'].post(f'/api/v1/projects/{pid}/publish', json={'published': True, 'summary': '作品', 'tags': []}).status_code == 400
    assert other.get(f'/api/v1/projects/{pid}/file?path=main.py').status_code == 403
    assert other.put(f'/api/v1/projects/{pid}/file', json={'path': 'hack.py', 'content': '', 'message': 'x'}).status_code == 403


def test_staff_review_and_no_style_automatic_grade(classroom):
    row = submit(classroom)
    ta = classroom['client']('ta')
    assert classroom['student'].post(f"/api/v1/submissions/{row['id']}/review", json={'outcome': 'approved'}).status_code == 403
    assert ta.post(f"/api/v1/submissions/{row['id']}/review", json={'outcome': 'graded', 'score': 50}).status_code == 400
    assert ta.post(f"/api/v1/submissions/{row['id']}/review", json={'outcome': 'graded', 'score': 200, 'reason': '逻辑问题'}).status_code == 400
    assert ta.post(f"/api/v1/submissions/{row['id']}/review", json={'outcome': 'approved'}).json()['score'] == 100


@pytest.mark.asyncio
async def test_static_works_without_ai_and_never_sets_score(classroom):
    row = submit(classroom)
    result = await jobs.process(row['job_id'])
    assert result['assessment'] is None
    assert result['ai_available'] is False
    assert result['static']['executed'] is False
    assert classroom['student'].get(f"/api/v1/submissions/{row['id']}").json()['score'] is None


@pytest.mark.asyncio
async def test_ai_pass_still_requires_human_review(classroom, monkeypatch):
    from app.config import settings
    from app import ai
    monkeypatch.setattr(settings, 'ai_base_url', 'http://localhost/v1')
    monkeypatch.setattr(settings, 'ai_model', 'test')
    async def assessment(*args):
        return {'conclusion': 'suggested_pass', 'summary': '逻辑符合题目', 'requirements': [], 'findings': [], 'executed': False}
    monkeypatch.setattr(ai, 'assess', assessment)
    row = submit(classroom)
    await jobs.process(row['job_id'])
    item = classroom['student'].get(f"/api/v1/submissions/{row['id']}").json()
    assert item['ai_report']['assessment']['conclusion'] == 'suggested_pass'
    assert item['score'] is None and item['status'] == 'awaiting_review'


def test_stale_file_update_is_rejected(classroom):
    client = classroom['student']; pid = classroom['project']['id']
    body = {'path': 'main.py', 'sha': 'wrong', 'content': 'print(3)', 'message': 'x'}
    assert client.put(f'/api/v1/projects/{pid}/file', json=body).status_code == 409
    assert client.put(f'/api/v1/projects/{pid}/file', json={**body, 'path': '../secret.py'}).status_code == 400


def test_csrf_and_login_errors(service):
    client = service['client']('student')
    client.headers.pop('X-CSRF-Token')
    assert client.post('/api/v1/projects', json={'name': 'x', 'repo': 'x'}).status_code == 403
    assert client.post('/api/v1/auth/login', json={'username': 'student', 'password': 'wrong'}).status_code == 401
    assert client.get('/api/v1/auth/sso/start').status_code == 501


def test_account_import_partial_failures(service):
    admin = service['client']('admin')
    content = 'username,identity,name,role,email,password\nnewstudent,2026001,张同学,student,,Password!2026\ninvalid,2026002,李同学,teacher,,short\n'
    response = admin.post('/api/v1/users/import', files={'file': ('users.csv', content.encode('utf-8'), 'text/csv')})
    assert response.status_code == 200
    assert [row['ok'] for row in response.json()['results']] == [True, False]
    assert service['client']('teacher').get('/api/v1/users').status_code == 403


def test_password_reset_invalidates_all_sessions(service):
    student = service['client']('student'); admin = service['client']('admin')
    uid = student.get('/api/v1/auth/me').json()['user']['id']
    assert admin.post(f'/api/v1/users/{uid}/password', json={'password': 'NewPassword!2026'}).status_code == 200
    assert student.get('/api/v1/auth/me').status_code == 401


def test_signed_native_git_push_audit(classroom):
    from app.config import settings
    project = classroom['project']; person = classroom['student'].get('/api/v1/auth/me').json()['user']
    payload = {'repository': {'name': project['repo'], 'owner': {'login': 'student'}}, 'pusher': {'id': person['gitea_id'], 'login': 'student'}, 'commits': [{}], 'ref': 'refs/heads/main'}
    raw = json.dumps(payload).encode()
    signature = hmac.new(settings.webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
    client = classroom['student']
    assert client.post('/api/v1/hooks/gitea', content=raw, headers={'X-Gitea-Signature': 'bad'}).status_code == 403
    headers = {'X-Gitea-Signature': signature, 'X-Gitea-Event': 'push', 'X-Gitea-Delivery': 'test-delivery'}
    assert client.post('/api/v1/hooks/gitea', content=raw, headers=headers).status_code == 200
    assert client.post('/api/v1/hooks/gitea', content=raw, headers=headers).status_code == 200
    with classroom['db']() as db:
        assert len(db.scalars(select(Audit).where(Audit.action == 'git.push')).all()) == 1


def test_assignment_contract_is_frozen_after_submission(classroom):
    submit(classroom)
    assignment = classroom['assignment']
    body = {k: assignment[k] for k in ('title','description','constraints','examples','languages','deadline','max_score','team','template_project_id','similarity_threshold')}
    body['max_score'] = 80
    assert classroom['teacher'].put(f"/api/v1/assignments/{assignment['id']}", json=body).status_code == 409


def test_other_course_staff_cannot_read(classroom):
    teacher = classroom['client']('admin')
    teacher.post('/api/v1/users', json={'username': 'outsider', 'identity': 'T2', 'name': '其他教师', 'role': 'teacher', 'password': 'Password!2026'})
    outsider = classroom['client']('outsider')
    assert outsider.get(f"/api/v1/projects/{classroom['project']['id']}").status_code == 403
    assert outsider.get(f"/api/v1/assignments/{classroom['assignment']['id']}").status_code == 403


def test_course_membership_cannot_elevate_student_role(classroom):
    endpoint = f"/api/v1/courses/{classroom['course']['id']}/members"
    for role in ('teacher', 'ta'):
        result = classroom['teacher'].post(endpoint, json={'username': 'other', 'role': role})
        assert result.status_code == 400


def test_team_dashboard_counts_participating_students(classroom):
    room = classroom
    course_id = room['course']['id']
    assignment = room['teacher'].post(f'/api/v1/courses/{course_id}/assignments', json={'title': '小组求和', 'team': True}).json()
    workspace = room['ready_workspace'](room['student'], assignment['id'])
    project_id = workspace['project_id']
    result = room['student'].post(f'/api/v1/projects/{project_id}/members', json={'username': 'other'})
    assert result.status_code == 200
    assert room['student'].put(f'/api/v1/projects/{project_id}/file', json={'path': 'main.py', 'content': 'print(1)', 'message': '完成小组代码'}).status_code == 200
    result = room['student'].post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': project_id})
    assert result.status_code == 201
    progress = next(x for x in room['teacher'].get('/api/v1/dashboard').json()['assignments'] if x['id'] == assignment['id'])
    assert progress['submitted'] == 2 and progress['total'] == 2
    assert progress['submission_count'] == 1


def test_cpp_assignment_accepts_shared_h_header_extension(classroom):
    room = classroom
    assignment = room['assignment']
    body = {key: assignment[key] for key in ('title', 'description', 'constraints', 'examples', 'deadline', 'max_score', 'team', 'template_project_id', 'similarity_threshold')}
    body['languages'] = ['cpp']
    assert room['teacher'].put(f"/api/v1/assignments/{assignment['id']}", json=body).status_code == 200
    repo = room['git'].repositories[('student', room['project']['repo'])]
    room['git'].snapshot(repo, {'api.h': 'class Sum { public: int result() { return 1; } };'})
    assert room['student'].post(f"/api/v1/assignments/{assignment['id']}/submissions", json={'project_id': room['project']['id']}).status_code == 201
