import asyncio
import pytest
from sqlalchemy import select
from app import jobs, ai
from app.models import Job, Conversation
from app.config import settings


@pytest.mark.asyncio
async def test_worker_recovers_running_job_after_restart(classroom):
    result = classroom['student'].post(f"/api/v1/assignments/{classroom['assignment']['id']}/submissions", json={'project_id':classroom['project']['id']}).json()
    with classroom['db']() as db:
        job = db.get(Job, result['job_id'])
        job.status = 'running'
        db.commit()
    stop = asyncio.Event()
    task = asyncio.create_task(jobs.worker(stop))
    for _ in range(100):
        await asyncio.sleep(.05)
        with classroom['db']() as db:
            status = db.get(Job, result['job_id']).status
        if status == 'completed':
            break
    stop.set()
    await task
    assert status == 'completed'
    with classroom['db']() as db:
        report = db.get(Job, result['job_id']).result
        assert report['commit_sha'] == result['commit_sha']


def test_chat_permissions_and_saved_stream(classroom, monkeypatch):
    monkeypatch.setattr(settings,'ai_base_url','http://localhost/v1')
    monkeypatch.setattr(settings,'ai_model','test')
    async def stream(messages):
        assert 'main.py' in messages[0]['content']
        yield '这段代码'
        yield '求列表之和。'
    monkeypatch.setattr(ai,'stream_chat',stream)
    body = {'project_id':classroom['project']['id'],'path':'main.py','message':'解释代码'}
    other = classroom['client']('other')
    assert other.post('/api/v1/ai/chat',json=body).status_code == 403
    result = classroom['student'].post('/api/v1/ai/chat',json=body)
    assert result.status_code == 200
    assert 'event: done' in result.text
    assert '这段代码' in result.text
    conversations = classroom['student'].get('/api/v1/ai/conversations?project_id='+str(body['project_id'])).json()
    assert conversations[0]['messages'][-1]['content'] == '这段代码求列表之和。'
    with classroom['db']() as db:
        item = db.get(Conversation, conversations[0]['id'])
        item.messages = [{'role': 'user' if i % 2 == 0 else 'assistant', 'content': str(i)} for i in range(16)]
        db.commit()
    continued = classroom['student'].post('/api/v1/ai/chat', json={**body, 'conversation_id': conversations[0]['id']})
    assert 'event: done' in continued.text
    history = classroom['student'].get('/api/v1/ai/conversations?project_id='+str(body['project_id'])).json()[0]['messages']
    assert len(history) == 18 and history[0]['content'] == '0'
    # 他人的私有对话即使同项目公开，也不能复用。
    classroom['student'].post(f"/api/v1/projects/{body['project_id']}/publish",json={'published':True})
    assert other.post('/api/v1/ai/chat',json={**body,'conversation_id':conversations[0]['id']}).status_code == 403


def test_failed_job_retry_is_owner_only(classroom):
    with classroom['db']() as db:
        actor = classroom['student'].get('/api/v1/auth/me').json()['user']['id']
        job = Job(kind='review',actor_id=actor,payload={'submission_id':123},status='failed',error='temporary',attempts=3)
        db.add(job); db.commit(); job_id = job.id
    assert classroom['client']('other').post(f'/api/v1/jobs/{job_id}/retry').status_code == 403
    result = classroom['student'].post(f'/api/v1/jobs/{job_id}/retry').json()
    assert result['status']=='pending' and result['attempts']==0
