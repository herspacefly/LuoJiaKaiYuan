"""Read bounded provider SSE and preview the workbench's JSON reply envelope."""
from codecs import BOM_UTF8
import json
import re


MAX_MODEL_JSON_BYTES = 128 * 1024
MAX_STREAM_BYTES = 8 * 1024 * 1024
MAX_EVENT_BYTES = 256 * 1024
_REPLY_OPEN = re.compile(r'\s*(?:```(?i:json)?[^\S\r\n]*\r?\n\s*)?\{\s*"(reply|question)"\s*:\s*"')
_PLAIN_JSON_STRING = re.compile(r'[^"\\\x00-\x1f\ud800-\udfff]+')


def _lines(response):
    previous_cr = False
    pending = b''
    size = 0
    while block := response.read1(16 * 1024):
        size += len(block)
        if size > MAX_STREAM_BYTES:
            raise ValueError()
        if previous_cr:
            block = block.removeprefix(b'\n')
        if not block:
            previous_cr = False
            continue
        previous_cr = block.endswith(b'\r')
        lines = (pending + block.replace(b'\r\n', b'\n').replace(b'\r', b'\n')).split(b'\n')
        if any(len(line) > MAX_EVENT_BYTES for line in lines):
            raise ValueError()
        yield from lines[:-1]
        pending = lines[-1]


def _events(response):
    name = ''
    data = []
    size = 0
    for index, line in enumerate(_lines(response)):
        if index == 0:
            line = line.removeprefix(BOM_UTF8)
        if not line:
            if data:
                yield name, b'\n'.join(data).decode('utf-8')
            name, data, size = '', [], 0
            continue
        if line.startswith(b':'):
            yield '', None
            continue
        field, _, value = line.partition(b':')
        if field == b'event':
            name = value.removeprefix(b' ').decode('utf-8')
        elif field == b'data':
            size += len(value) + 1
            if size > MAX_EVENT_BYTES:
                raise ValueError()
            data.append(value.removeprefix(b' '))


class ReplyPreview:
    """Emit only decoded leading reply or question text, holding credential prefixes."""

    def __init__(self, callback, key):
        self.callback = callback
        self.key = key
        self.buffer = ''
        self.held = ''
        self.emitted = 0
        self.limit = 0
        self.closed = False

    def _emit(self, text):
        text = (self.held + text)[:self.limit - self.emitted]
        if self.key in text:
            self.closed = True
            self.held = ''
            return
        maximum = min(len(text), len(self.key) - 1)
        hold = next((size for size in range(maximum, 0, -1) if self.key.startswith(text[-size:])), 0)
        ready = text[:-hold] if hold else text
        self.held = text[-hold:] if hold else ''
        if ready:
            self.callback(ready)
            self.emitted += len(ready)

    def feed(self, text):
        if self.closed:
            return
        self.buffer += text
        if not self.limit:
            match = _REPLY_OPEN.match(self.buffer)
            if not match:
                if len(self.buffer) >= 256:
                    self.closed = True
                    self.buffer = ''
                return
            self.limit = 260 if match[1] == 'question' else 4000
            self.buffer = self.buffer[match.end():]
        buffer = self.buffer
        decoded = []
        while buffer:
            if match := _PLAIN_JSON_STRING.match(buffer):
                decoded.append(match[0])
                buffer = buffer[match.end():]
                continue
            if buffer[0] != '\\':
                self.closed = True
                buffer = ''
                break
            if len(buffer) == 1:
                break
            length = 6 if buffer[1] == 'u' else 2
            if len(buffer) < length:
                break
            try:
                decoded_escape = json.loads('"' + buffer[:length] + '"')
                if 0xD800 <= ord(decoded_escape) <= 0xDBFF:
                    length += 6
                    if len(buffer) < length:
                        break
                    decoded_escape = json.loads('"' + buffer[:length] + '"')
                if len(decoded_escape) != 1 or decoded_escape == '\x00':
                    raise ValueError()
                decoded_escape.encode('utf-8')
            except (ValueError, TypeError):
                self.closed = True
                buffer = ''
                break
            decoded.append(decoded_escape)
            buffer = buffer[length:]
        self.buffer = buffer
        if decoded:
            self._emit(''.join(decoded))
        if self.emitted >= self.limit:
            self.closed = True

    def finish(self, plan):
        if set(plan) in ({'reply'}, {'question'}):
            field, text = next(iter(plan.items()))
            limit = 260 if field == 'question' else 4000
            if isinstance(text, str) and 0 < len(text.strip()) <= limit:
                remaining = text[self.emitted:limit]
                if remaining:
                    self.callback(remaining)


class ModelStream:
    def __init__(self, protocol, preview):
        self.protocol = protocol
        self.preview = preview
        self.chunks = []
        self.size = 0
        self.usage = {}
        self.finished = False

    def _text(self, text):
        if not isinstance(text, str) or self.finished and text:
            raise ValueError()
        self.size += len(text.encode('utf-8'))
        if self.size > MAX_MODEL_JSON_BYTES:
            raise ValueError()
        if text:
            self.chunks.append(text)
            self.preview.feed(text)

    def _usage(self, usage):
        if isinstance(usage, dict):
            self.usage.update(usage)

    def _openai(self, _, chunk):
        self._usage(chunk.get('usage'))
        for choice in chunk['choices']:
            if choice.get('index', 0) != 0:
                continue
            delta = choice.get('delta') or {}
            if delta.get('refusal') or delta.get('tool_calls') or delta.get('function_call'):
                raise ValueError()
            if delta.get('content') is not None:
                self._text(delta['content'])
            if (reason := choice.get('finish_reason')) is not None:
                if reason != 'stop':
                    raise ValueError()
                self.finished = True

    def _responses(self, name, chunk):
        if name in ('response.failed', 'response.incomplete', 'response.refusal.delta', 'response.refusal.done'):
            raise ValueError()
        if name == 'response.output_text.delta':
            self._text(chunk['delta'])
        if name == 'response.completed':
            response = chunk['response']
            if response.get('status') != 'completed':
                raise ValueError()
            output = ''.join(part['text'] for item in response['output'] if item.get('type') == 'message'
                             for part in item['content'] if part.get('type') == 'output_text')
            if self.chunks and output != ''.join(self.chunks):
                raise ValueError()
            if not self.chunks:
                self._text(output)
            self._usage(response.get('usage'))
            self.finished = True
            return True
        return False

    def _anthropic(self, name, chunk):
        if name == 'message_start':
            self._usage(chunk['message'].get('usage'))
        elif name == 'content_block_start':
            content = chunk['content_block']
            if content['type'] == 'text':
                self._text(content['text'])
        elif name == 'content_block_delta':
            delta = chunk['delta']
            if delta['type'] == 'text_delta':
                self._text(delta['text'])
        elif name == 'message_delta':
            reason = chunk['delta'].get('stop_reason')
            if reason not in (None, 'end_turn', 'stop_sequence'):
                raise ValueError()
            self._usage(chunk.get('usage'))
        elif name == 'message_stop':
            self.finished = True
            return True
        return False

    def _gemini(self, _, chunk):
        if chunk.get('promptFeedback', {}).get('blockReason'):
            raise ValueError()
        self._usage(chunk.get('usageMetadata'))
        for candidate in chunk.get('candidates', []):
            if candidate.get('index', 0) != 0:
                continue
            for part in candidate.get('content', {}).get('parts', []):
                if 'text' in part and not part.get('thought'):
                    self._text(part['text'])
            if (reason := candidate.get('finishReason')) is not None:
                if reason != 'STOP':
                    raise ValueError()
                self.finished = True

    def read(self, response):
        if response.length is not None and response.length > MAX_STREAM_BYTES:
            raise ValueError()
        consume, input_field, output_field = {
            'chat_completions': (self._openai, 'prompt_tokens', 'completion_tokens'),
            'responses': (self._responses, 'input_tokens', 'output_tokens'),
            'messages': (self._anthropic, 'input_tokens', 'output_tokens'),
            'gemini': (self._gemini, 'promptTokenCount', 'candidatesTokenCount'),
        }[self.protocol]
        for event, raw in _events(response):
            if raw is None:
                self.preview.callback('')
                continue
            if raw == '[DONE]' and self.protocol == 'chat_completions':
                self.finished = True
                break
            chunk = json.loads(raw)
            if not isinstance(chunk, dict):
                raise ValueError()
            name = chunk.get('type') or event
            if event == 'error' or name == 'error' or chunk.get('error'):
                raise ValueError()
            emitted = self.preview.emitted
            complete = consume(name, chunk)
            if emitted == self.preview.emitted:
                self.preview.callback('')
            if complete:
                break
        if not self.finished or not self.chunks:
            raise ValueError()
        return ''.join(self.chunks), self.usage, input_field, output_field
