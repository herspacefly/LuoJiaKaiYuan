import pytest
from fastapi import HTTPException
from app.gitea import git
from app.models import Project, Job
from app import jobs, ai
from app.config import settings


@pytest.mark.asyncio
async def test_commit_draft_uses_fixed_code_diff_without_writing_repo(classroom, monkeypatch):
    room = classroom
    repo = room['git'].repositories[('student', room['project']['repo'])]
    base = repo['branches']['main']
    room['student'].put(f"/api/v1/projects/{room['project']['id']}/file", json={'path': 'extra.py', 'content': 'def square(x):\n    return x*x\n', 'message': '添加平方函数'})
    ref = repo['branches']['main']
    monkeypatch.setattr(settings, 'ai_base_url', 'http://localhost/v1')
    monkeypatch.setattr(settings, 'ai_model', 'test')
    async def completion(messages):
        prompt = messages[0]['content']
        assert '+def square(x)' in prompt and '+    return x*x' in prompt
        assert base in prompt and ref in prompt
        return '添加平方函数'
    monkeypatch.setattr(ai, 'completion', completion)
    result = room['student'].post('/api/v1/ai/generate', json={'kind': 'commit', 'project_id': room['project']['id'], 'ref': 'main', 'base': base}).json()
    assert result['payload']['ref'] == ref
    generated = await jobs.process(result['id'])
    assert generated['draft'] is True and generated['text'] == '添加平方函数'
    assert repo['branches']['main'] == ref  # 草稿生成没有写回 Git。


def test_diff_tracks_deletions_and_skips_generated_files(classroom):
    repo = classroom['git'].repositories[('student', classroom['project']['repo'])]
    base = repo['branches']['main']
    ref = classroom['git'].snapshot(repo, {'README.md': '# New\n', 'dist/generated.js': 'generated'}, 'main')
    with classroom['db']() as db:
        project = db.get(Project, classroom['project']['id'])
        diff = git.diff(project, base, ref)
    assert {x['path'] for x in diff['files']} == {'main.py', 'README.md'}
    deleted = next(x for x in diff['files'] if x['path'] == 'main.py')
    assert deleted['status'] == 'deleted' and '-def total(items):' in deleted['patch']


@pytest.mark.asyncio
async def test_unsaved_commit_draft_and_stale_version_protection(classroom, monkeypatch):
    room = classroom
    pid = room['project']['id']
    file = room['student'].get(f'/api/v1/projects/{pid}/file?path=main.py').json()
    monkeypatch.setattr(settings, 'ai_base_url', 'http://localhost/v1')
    monkeypatch.setattr(settings, 'ai_model', 'test')
    async def completion(messages):
        assert '+    return sum(items)' in messages[0]['content']
        assert '-    value = 0' in messages[0]['content']
        return '简化列表求和实现'
    monkeypatch.setattr(ai, 'completion', completion)
    body = {'project_id': pid, 'kind': 'commit', 'path': 'main.py', 'content': 'def total(items):\n    return sum(items)\n', 'blob_sha': file['sha']}
    response = room['student'].post('/api/v1/ai/generate', json=body)
    assert response.status_code == 200, response.text
    result = await jobs.process(response.json()['id'])
    assert result['draft'] is True and result['text'] == '简化列表求和实现'
    assert room['student'].get(f'/api/v1/projects/{pid}/file?path=main.py').json()['text'] == file['text']
    assert room['student'].post('/api/v1/ai/generate', json={**body, 'blob_sha': 'stale'}).status_code == 409
    assert room['client']('other').post('/api/v1/ai/generate', json=body).status_code == 403
