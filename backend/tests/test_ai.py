import json
from types import SimpleNamespace
import httpx
import pytest
from fastapi import HTTPException
from app import ai
from app.config import settings


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setattr(settings, 'ai_base_url', 'http://localhost/v1')
    monkeypatch.setattr(settings, 'ai_model', 'test-model')
    monkeypatch.setattr(settings, 'ai_mode', 'development')
    original = httpx.AsyncClient
    def transport(handler):
        monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    return transport


@pytest.mark.asyncio
async def test_openai_protocol_and_valid_assessment(model):
    def respond(request):
        data = json.loads(request.content)
        assert data['model'] == 'test-model'
        assert '不能声称运行通过' in data['messages'][0]['content']
        result = {'conclusion': 'suggested_pass', 'summary': '逻辑符合要求，待教师复核', 'requirements': ['返回总和'], 'findings': [{'path': 'a.py', 'line': 1, 'category': 'comments', 'message': '可补充注释，不扣分'}]}
        return httpx.Response(200, json={'choices': [{'message': {'content': json.dumps(result)}}]})
    model(respond)
    result = await ai.assess(SimpleNamespace(title='总和',description='求和',constraints='',examples=''), {'a.py': 'print(1)'})
    assert result['executed'] is False and result['conclusion'] == 'suggested_pass'


@pytest.mark.asyncio
async def test_invalid_response_does_not_become_grade(model):
    model(lambda _: httpx.Response(200, json={'choices': [{'message': {'content': '{"score":100}'}}]}))
    with pytest.raises(HTTPException) as exc:
        await ai.assess(SimpleNamespace(title='题目',description='',constraints='',examples=''), {'a.py': 'print(1)'})
    assert exc.value.status_code == 502


@pytest.mark.asyncio
async def test_timeout_and_empty_response(model):
    def timeout(request):
        raise httpx.ReadTimeout('timeout', request=request)
    model(timeout)
    with pytest.raises(HTTPException) as exc:
        await ai.completion([])
    assert exc.value.status_code == 502


def test_campus_mode_cannot_fallback(monkeypatch):
    monkeypatch.setattr(settings, 'ai_mode', 'campus')
    monkeypatch.setattr(settings, 'ai_model', 'test')
    monkeypatch.setattr(settings, 'ai_base_url', 'https://cloud.example/v1')
    assert '禁止' in settings.ai_error


@pytest.mark.asyncio
async def test_sse_stream_protocol(model):
    body = 'data: {"choices":[{"delta":{"content":"代码"}}]}\n\ndata: {"choices":[{"delta":{"content":"解释"}}]}\n\ndata: [DONE]\n\n'
    model(lambda _: httpx.Response(200, text=body, headers={'Content-Type': 'text/event-stream'}))
    assert ''.join([text async for text in ai.stream_chat([{'role': 'user', 'content': '解释代码'}])]) == '代码解释'


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', ['null', '{"choices":null}', '{"choices":[{"delta":{"content":42}}]}'])
async def test_malformed_sse_returns_descriptive_error(model, payload):
    model(lambda _: httpx.Response(200, text='data: ' + payload + '\n\n', headers={'Content-Type': 'text/event-stream'}))
    with pytest.raises(HTTPException) as exc:
        _ = [delta async for delta in ai.stream_chat([])]
    assert exc.value.status_code == 502
