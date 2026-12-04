"""Transport for a bounded, synchronous workbench turn that streams to the browser."""
from collections import deque
import json
from threading import Condition, Event, Thread

from flask import Response
import psycopg

from .store import StaleTurn


def frame(event, payload):
    encoded = json.dumps(payload, separators=(',', ':'))
    return f'event: {event}\ndata: {encoded}\n\n'


def event_response(body):
    return Response(body, content_type='text/event-stream; charset=utf-8',
                    headers={'X-Accel-Buffering': 'no'})


class TurnStream:
    def __init__(self):
        self.disconnected = Event()
        self.pending = deque()
        self.ready = Condition()

    def emit(self, event, payload):
        with self.ready:
            if self.disconnected.is_set():
                return
            if event == 'delta' and self.pending and self.pending[-1][0] == 'delta':
                self.pending[-1][1]['text'] += payload['text']
            else:
                self.pending.append((event, payload))
            self.ready.notify()

    def events(self):
        while True:
            with self.ready:
                self.ready.wait_for(lambda: bool(self.pending), timeout=5)
                entry = self.pending.popleft() if self.pending else None
            if entry is None:
                yield ': keep-alive\n\n'
                continue
            event, payload = entry
            yield frame(event, payload)
            if event in ('receipt', 'error'):
                return

    def response(self, run, receipt, request_id, release, logger):
        self.emit('status', {key: receipt[key] for key in ('turn_id', 'status', 'summary')})
        finished = Event()

        def depart(signal, other):
            # Both execution and the WSGI stream must finish before reusing the slot.
            with self.ready:
                if not signal.is_set():
                    signal.set()
                    if other.is_set():
                        release()

        def produce():
            try:
                result = run(self)
            except psycopg.Error:
                self.emit('error', {'code': 'STORAGE_UNAVAILABLE', 'request_id': request_id})
            except StaleTurn:
                self.emit('error', {'code': 'TURN_STATE_CHANGED', 'request_id': request_id})
            except Exception:
                logger.error('Unexpected chat stream failure for request %s', request_id)
                self.emit('error', {'code': 'INTERNAL_ERROR', 'request_id': request_id})
            else:
                self.emit('receipt', result)
            finally:
                depart(finished, self.disconnected)

        response = event_response(self.events())
        response.call_on_close(lambda: depart(self.disconnected, finished))
        Thread(target=produce, name='chat-turn', daemon=True).start()
        return response
