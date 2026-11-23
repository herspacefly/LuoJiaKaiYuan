"""Separate browser, webhook and mutually-authenticated controller listeners."""
import hashlib
import json
import os
from pathlib import Path
import ssl
from urllib.parse import urlsplit

from flask import Flask, current_app, jsonify, request, session
from werkzeug.serving import WSGIRequestHandler, make_server
from sqlalchemy import select
from c03.app import create_app as create_c03, db, identity, require_repository, BoundaryError, PREFIX
from .ledger import Ledger, Task, Report, Worker, Revision, strict_json, require, TERMINAL, private_bytes
from luojia_gitea.client import validate_json_value


def private_json(path):
    return strict_json(private_bytes(path,131072))


def create_app(config=None, *, ledger_class=Ledger):
    config=dict(config or {})
    if 'C04_REGISTRY' not in config:
        config['C04_REGISTRY']=private_json(os.environ['C04_REGISTRY_FILE'])
    if 'C04_HOOK_KEYS' not in config:
        keys=private_json(os.environ['C04_HOOK_KEYS_FILE'])
        config['C04_HOOK_KEYS']=[{**k,'key':bytes.fromhex(k['key'])} for k in keys]
    config.setdefault('C04_EVENT_TOKEN',os.environ.get('C04_EVENT_TOKEN'))
    app=create_c03(config)
    ledger=app.extensions['c04']=ledger_class(app,config.get('C04_CLOCK',lambda:__import__('time').time_ns()//1000000000))

    @app.before_request
    def form_text_boundary():
        # C08/C09 browser forms bypass strict_json. Apply the same text rule to
        # every value and key, including repeated fields, before any mutation.
        if request.method == 'POST' and request.mimetype in ('application/x-www-form-urlencoded', 'multipart/form-data'):
            try:
                validate_json_value(request.form.to_dict(flat=False))
            except (ValueError, UnicodeError, RecursionError):
                raise BoundaryError('BAD_REQUEST', 400) from None

    @app.get(PREFIX+'/tasks/<task_id>')
    def task_read(task_id):
        # Authentication precedes object existence checks; ACL uses the stored repo ID.
        identity();task=db.session.get(Task,task_id)
        require(task is not None,'NOT_FOUND',404);require_repository(task.repository_id)
        return jsonify(task_json(task))

    @app.get(PREFIX+'/security/reports/<report_id>')
    def report_read(report_id):
        identity();report=db.session.get(Report,report_id)
        require(report is not None,'NOT_FOUND',404);require_repository(report.repository_id)
        require(report.content is not None,'REPORT_EXPIRED',410)
        return jsonify(id=report.id,task_id=report.task_id,binding=report.content['binding'],
                       execution=report.content['execution'],cleanup=report.content['cleanup'],
                       coverage=report.content['coverage'],intelligence=report.content['intelligence'],
                       verdict=report.content['verdict'],findings=report.content['findings'],
                       gate_eligible=False,expires=report.expires,retain_until=report.retain_until)

    @app.post(PREFIX+'/scan/tasks')
    def submit():
        user,_=identity();require(request.mimetype=='application/json','BAD_REQUEST',400);payload=strict_json(request.get_data())
        require(type(payload) is dict,'BAD_REQUEST',400)
        require_repository(payload.get('repository_id'),write=True)
        task,duplicate=ledger.submit(user,session['grant_id'],request.headers.get('Idempotency-Key'),payload)
        return jsonify(task_json(task)|{'duplicate':duplicate}),202

    @app.post(PREFIX+'/tasks/<task_id>/cancel')
    def cancel(task_id):
        user,_=identity();require(request.get_data() in (b'',b'{}'),'BAD_REQUEST',400)
        task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        require_repository(task.repository_id,write=True)
        return jsonify(task_json(ledger.cancel(task_id,user,session['grant_id'])))

    @app.cli.command('init-c04-db')
    def init_db():
        # C03 checks the actual independent database role before any table creation.
        result=app.test_cli_runner().invoke(args=['init-db'])
        require(result.exit_code==0,'MIGRATION_FAILED',503)
        require(all(row.id==1 for row in db.session.scalars(select(Revision))),'MIGRATION_REQUIRED',503)
        for row in app.config['C04_REGISTRY'].get('workers',[]):
            require(set(row)=={'id','fingerprint','profiles'} and len(row['fingerprint'])==64)
            old=db.session.get(Worker,row['id'])
            if old is None: db.session.add(Worker(**row))
            else: require(old.fingerprint==row['fingerprint'] and old.profiles==row['profiles'],'WORKER_CONFIG_CHANGED',409)
        if db.session.get(Revision,1) is None:
            db.session.add(Revision(id=1))
        db.session.commit()
        print('C04 schema v1 ready')

    @app.cli.command('recover-c04')
    def recover():
        ledger.recover();ledger.reconcile();ledger.purge();print('C04 reconcile completed; no jobs executed')

    return app


def task_json(task):
    return {'id':task.id,'kind':task.kind,'binding':task.binding,'status':task.status,
            'attempt':task.attempt,'created_at':task.created,'deadline_at':task.deadline,
            'lease':Ledger.lease(task) if task.status=='running' else None,
            'report_id':task.report_id,'error':task.error,'gate_eligible':False}


def channel_app(user_app,kind):
    """These applications NEVER share the browser listener or accept Cookie identities."""
    require(kind in ['events','worker'])
    app=Flask('c04-'+kind)
    app.config['MAX_CONTENT_LENGTH']=131072
    ledger=user_app.extensions['c04']

    @app.before_request
    def boundary():
        require(request.is_secure,'HTTPS_REQUIRED',400)
        require(not request.headers.get('Cookie') and not request.headers.get('Authorization'),'CHANNEL_IDENTITY_REJECTED',401)
        require(not any(k.lower().startswith(('x-user','x-auth','x-remote','x-forwarded')) for k in request.headers.keys()),'CHANNEL_IDENTITY_REJECTED',401)

    @app.errorhandler(Exception)
    def error(exc):
        with user_app.app_context(): db.session.rollback()
        if isinstance(exc,BoundaryError): return jsonify(error={'code':exc.code}),exc.status
        from werkzeug.exceptions import HTTPException
        if isinstance(exc,HTTPException): return jsonify(error={'code':'BAD_REQUEST'}),exc.code
        return jsonify(error={'code':'DEPENDENCY_UNAVAILABLE'}),503

    @app.after_request
    def safe(response):
        response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Content-Security-Policy']="default-src 'none'";return response

    if kind=='events':
        @app.post(PREFIX+'/webhooks/gitea')
        def event():
            with user_app.app_context():
                record,duplicate=ledger.receive(request.headers,request.get_data())
                return jsonify(event_id=record.id,task_id=record.task_id,disposition=record.disposition,duplicate=duplicate),202
    else:
        @app.post('/internal/v1/commands')
        def commands():
            with user_app.app_context(): return jsonify(commands=ledger.commands(peer()))

        @app.post('/internal/v1/commands/<command_id>/ack')
        def acknowledge(command_id):
            with user_app.app_context(): ledger.acknowledge(peer(),command_id);return '',204

        @app.post('/internal/v1/tasks/claim')
        def claim():
            require(request.get_data() in (b'',b'{}'),'BAD_REQUEST',400)
            with user_app.app_context():
                task=ledger.claim(peer());return (jsonify(task_json(task)),200) if task else ('',204)

        @app.post('/internal/v1/tasks/<task_id>/inputs')
        def inputs(task_id):
            with user_app.app_context():
                data=strict_json(request.get_data());require(type(data) is dict and set(data)=={'lease'})
                raw=ledger.inputs(peer(),task_id,data['lease'])
                return raw,200,{'Content-Type':'application/octet-stream','Content-Disposition':'attachment; filename=input.bin'}

        @app.post('/internal/v1/tasks/<task_id>/renew')
        def renew(task_id):
            with user_app.app_context():
                data=strict_json(request.get_data());require(type(data) is dict and set(data)=={'lease'})
                return jsonify(task_json(ledger.renew(peer(),task_id,data['lease'])))

        @app.post('/internal/v1/tasks/<task_id>/results')
        def result(task_id):
            with user_app.app_context():
                data=strict_json(request.get_data());require(type(data) is dict and set(data)=={'lease','report'})
                record,duplicate=ledger.result(peer(),task_id,data['lease'],data['report'])
                return jsonify(report_id=record.id,duplicate=duplicate,gate_eligible=False)
    return app


def peer():
    fingerprint=request.environ.get('c04.verified_peer')
    require(type(fingerprint) is str and len(fingerprint)==64,'WORKER_UNAUTHENTICATED',401)
    return fingerprint


class QuietTLSHandler(WSGIRequestHandler):
    def log(self,*args,**kwargs): pass

    def make_environ(self):
        env=super().make_environ()
        # Only DER from the verified TLS socket is accepted, never HTTP identity headers.
        certificate=self.connection.getpeercert(binary_form=True)
        if certificate: env['c04.verified_peer']=hashlib.sha256(certificate).hexdigest()
        return env


def server(app,port,cert,key,client_ca=None):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert,key)
    if client_ca:
        context.load_verify_locations(client_ca);context.verify_mode=ssl.CERT_REQUIRED
    return make_server('127.0.0.1',port,app,threaded=True,ssl_context=context,request_handler=QuietTLSHandler)
