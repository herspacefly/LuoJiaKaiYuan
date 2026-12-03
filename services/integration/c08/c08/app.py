"""C03/C04 identity composition with C08 review UI; no public report/permit API."""
import os
from pathlib import Path

import click
from flask import request,session,jsonify,render_template,redirect,url_for
from jinja2 import ChoiceLoader,FileSystemLoader
from sqlalchemy import select
from c03.app import db,identity,require_repository,PREFIX
from c03.platform_panel import register_platform_panel
from c04.app import create_app as create_c04,private_json
from c04.ledger import require,strict_json
from .native import AssignedLedger, dispatch
from .gitea_observer import GiteaMergeComponent
from .service import Service
from .models import Candidate,Item,Approval,MergeRequest,Evidence,UpstreamObservation
from .protocol import KINDS,hex64,policy


def create_app(config=None):
    config=dict(config or {})
    if 'C08_POLICY' not in config:
        path=os.environ['C08_POLICY_FILE'];config['C08_POLICY']=private_json(path);config['C08_POLICY_LOADER']=lambda:private_json(path)
    policy(config['C08_POLICY']);app=create_c04(config, ledger_class=AssignedLedger)
    app.jinja_loader=ChoiceLoader([FileSystemLoader(str(Path(__file__).parent/'templates')),app.jinja_loader]);svc=app.extensions['c08']=Service(app)
    register_platform_panel(app, 'ui')
    def form_token():
        if request.method=='POST' and request.path.startswith(PREFIX+'/gate/ui/') and request.mimetype=='application/x-www-form-urlencoded' and not request.headers.get('X-CSRF-Token'):
            request.environ['HTTP_X_CSRF_TOKEN']=request.form.get('csrf','')
    app.before_request_funcs[None].insert(0,form_token)
    def body(fields):
        require(request.mimetype=='application/json','BAD_REQUEST',400);value=strict_json(request.get_data());require(type(value) is dict and set(value)==set(fields),'BAD_REQUEST',400);return value
    def current(repo,number,write=False):
        actor,_=identity();require_repository(repo,write=write);return actor,svc.current(repo,number)
    def mutation(repo, number, fields, *, write=False):
        actor, row = current(repo, number, write=write)
        data = body(['expected_candidate', *fields])
        check_candidate(row, data.pop('expected_candidate'))
        return actor, row, data

    def check_candidate(row, expected_candidate):
        require(hex64(expected_candidate), 'BAD_REQUEST', 400)
        require(expected_candidate == row.id, 'STALE_CANDIDATE', 409)

    def form_integer(name):
        value = request.form.get(name, '')
        require(0 < len(value) <= 19 and value.isascii() and value.isdigit(), 'BAD_REQUEST', 400)
        return int(value)

    def detail(row):
        result=svc.evaluate(row.id)
        result['binding']=row.binding
        result['items']=[{'id':i.id,'text':i.text,'state':i.state,'reason':i.reason} for i in db.session.scalars(select(Item).where(Item.candidate==row.id))]
        result['approvals']=[{'actor':a.actor,'roles':a.roles,'expires':a.expires,'active':a.active} for a in db.session.scalars(select(Approval).where(Approval.candidate==row.id))]
        result['upstream']=[{'report_id':u.report_id,'reason':u.reason,'gate_eligible':False} for u in db.session.scalars(select(UpstreamObservation).where(UpstreamObservation.candidate==row.id))]
        result['evidence']=[{'kind':e.kind,'coverage':e.content['coverage'],'verdict':e.content['verdict'],'provenance':e.provenance,'expires':e.content['expires']} for eid in row.active_evidence.values() if (e:=db.session.get(Evidence,eid))]
        return result
    path=PREFIX+'/repositories/<int:repo>/pulls/<int:number>'
    @app.get(path+'/gate')
    def gate_read(repo,number):
        actor,row=current(repo,number);result=detail(row);svc.audit(row,actor,'gate-read');db.session.commit();return jsonify(result)
    @app.post(path + '/gate/approvals')
    def gate_approve(repo, number):
        actor, row, data = mutation(repo, number, ['version', 'reason', 'expires'])
        svc.approve(actor, row.id, **data, grant_id=session['grant_id'])
        return jsonify(candidate=row.id, version=row.version), 202

    @app.post(path + '/gate/approvals/revoke')
    def gate_revoke(repo, number):
        actor, row, data = mutation(repo, number, ['version'])
        svc.revoke(actor, row.id, **data)
        return '', 204

    @app.post(path + '/gate/items')
    def item_open(repo, number):
        actor, row, data = mutation(repo, number, ['version', 'text'], write=True)
        item = svc.open_item(actor, row.id, **data)
        return jsonify(id=item.id, state=item.state, version=row.version), 202

    @app.post(path + '/gate/items/<item_id>/resolve')
    def item_resolve(repo, number, item_id):
        actor, row, data = mutation(repo, number, ['version', 'reason'])
        svc.resolve(actor, row.id, item_id, **data)
        return jsonify(version=row.version), 200

    @app.post(path + '/gate/exceptions')
    def exception_request(repo, number):
        fields = ['version', 'finding', 'reason', 'expires', 'proof_digest']
        actor, row, data = mutation(repo, number, fields)
        case = svc.propose_exception(
            actor, row.id, data['version'], data['finding'], data['reason'],
            data['expires'], data['proof_digest'], grant_id=session['grant_id'],
        )
        return jsonify(id=case.id, state=case.state, version=row.version), 202

    @app.post(path + '/gate/exceptions/<eid>/approve')
    def exception_approve(repo, number, eid):
        actor, row, data = mutation(repo, number, ['version'])
        svc.approve_exception(actor, row.id, eid, data['version'], grant_id=session['grant_id'])
        return jsonify(version=row.version), 202

    @app.post(path + '/gate/exceptions/<eid>/revoke')
    def exception_revoke(repo, number, eid):
        actor, row, data = mutation(repo, number, ['version', 'reason'])
        svc.revoke_exception(actor, row.id, eid, **data)
        return jsonify(version=row.version), 200

    @app.post(path + '/merge-requests')
    def merge_request(repo, number):
        actor, row, data = mutation(repo, number, ['expected_head', 'expected_base'], write=True)
        item = svc.request_merge(
            actor, row.id, request.headers.get('Idempotency-Key'), data['expected_head'], data['expected_base'],
        )
        return jsonify(id=item.id, state=item.state, merged=False), 202

    @app.get(PREFIX+'/merge-requests/<mid>')
    def merge_read(mid):
        identity()
        item = db.session.get(MergeRequest, mid)
        require(item is not None, 'NOT_FOUND', 404)
        row = db.session.get(Candidate, item.candidate)
        require_repository(row.binding['repository_id'])
        platform_merged = item.state == 'merged' and item.scope == GiteaMergeComponent.scope
        return jsonify(id=item.id, state=item.state, error=item.error, scope=item.scope, platform_merged=platform_merged)
    @app.get(PREFIX+'/gate/ui/<int:repo>/<int:number>')
    def ui(repo,number):
        actor,row=current(repo,number);data=detail(row);svc.audit(row,actor,'gate-ui-read');db.session.commit();return render_template('gate.html',gate=data,csrf=session['csrf'],expires=svc.clock()+3600,prefix=PREFIX,repo=repo,number=number)
    @app.post(PREFIX + '/gate/ui/<int:repo>/<int:number>')
    def ui_write(repo, number):
        actor, row = current(repo, number)
        check_candidate(row, request.form.get('expected_candidate'))
        version = form_integer('version')
        command = request.form.get('command')
        if command == 'approve':
            expires = form_integer('expires')
            svc.approve(actor, row.id, version, request.form.get('reason', ''), expires, grant_id=session['grant_id'])
        elif command == 'resolve':
            svc.resolve(actor, row.id, request.form.get('item_id', ''), version, request.form.get('reason', ''))
        elif command == 'item':
            require_repository(repo, write=True)
            svc.open_item(actor, row.id, version, request.form.get('text', ''))
        else:
            require(False, 'BAD_REQUEST', 400)
        return redirect(url_for('ui', repo=repo, number=number), code=303)

    @app.cli.command('dispatch-c08')
    @click.argument('candidate')
    @click.argument('kind', type=click.Choice(KINDS))
    @click.argument('profile')
    def dispatch_check(candidate, kind, profile):
        require(hex64(candidate), 'INVALID_CANDIDATE', 422)
        task = dispatch(svc, candidate, kind, profile)
        click.echo(task.id)

    @app.cli.command('init-c08-db')
    def initialize():
        require(app.test_cli_runner().invoke(args=['init-c04-db']).exit_code==0,'MIGRATION_FAILED',503)
        print('C08 additive schema ready; no platform merge adapter activated')
    return app
