"""C03/C04 composition; management credentials are loaded by operator CLI only."""
import os
from pathlib import Path
from jinja2 import ChoiceLoader,FileSystemLoader
from flask import request,session,jsonify,render_template,redirect,url_for
from sqlalchemy import select
from c03.app import db,identity,PREFIX
from c04.app import create_app as create_c04,private_json
from c04.ledger import require,strict_json,sha
from .service import Service,Target,Case
from .ledger import ModeratedLedger
from .policy import validate


def create_app(config=None):
    config=dict(config or {})
    if 'C09_POLICY' not in config:
        path=os.environ['C09_POLICY_FILE'];config['C09_POLICY_LOADER']=lambda:private_json(path)
        config['C09_POLICY']=private_json(path)
    config.setdefault('C09_EXECUTION_LOCK',os.environ.get('C09_EXECUTION_LOCK'))
    validate(config['C09_POLICY'])
    app=create_c04(config)
    app.jinja_loader=ChoiceLoader([FileSystemLoader(str(Path(__file__).parent/'templates')),app.jinja_loader])
    svc=app.extensions['c09']=Service(app)
    app.extensions['c04']=ModeratedLedger(app,app.extensions['c04'].clock)

    def form_token():
        if request.method=='POST' and request.path.startswith(PREFIX+'/abuse/ui/') and request.mimetype=='application/x-www-form-urlencoded':
            if not request.headers.get('X-CSRF-Token'):request.environ['HTTP_X_CSRF_TOKEN']=request.form.get('csrf','')
    # C03 still performs its original Host/Origin/session/CSRF checks afterwards.
    app.before_request_funcs[None].insert(0,form_token)

    def body():
        require(request.mimetype=='application/json','BAD_REQUEST',400)
        value=strict_json(request.get_data());require(type(value) is dict,'BAD_REQUEST',400);return value

    @app.post(PREFIX+'/abuse/reports')
    def report_create():
        actor,_=identity();row,duplicate=svc.submit(actor,request.headers.get('Idempotency-Key'),body())
        return jsonify(svc.report_view(actor,row.id)|{'duplicate':duplicate}),202

    @app.get(PREFIX+'/abuse/reports/<rid>')
    def abuse_report_read(rid):return jsonify(svc.report_view(identity()[0],rid))

    @app.get(PREFIX+'/moderation/cases')
    def case_list():return jsonify(cases=svc.list_cases(identity()[0]))

    @app.get(PREFIX+'/abuse/ui/cases')
    def ui_cases():return render_template('cases.html',cases=svc.list_cases(identity()[0]),prefix=PREFIX)

    @app.get(PREFIX+'/moderation/cases/<cid>')
    def case_read(cid):return jsonify(svc.case_view(identity()[0],cid))

    @app.post(PREFIX+'/moderation/cases/<cid>/triage')
    def triage(cid):
        data=body();require(set(data)=={'version','classification'},'BAD_REQUEST',400)
        case=svc.triage(identity()[0],cid,data['version'],data['classification']);return jsonify(id=case.id,state=case.state,version=case.version)

    @app.post(PREFIX+'/moderation/cases/<cid>/decisions')
    def decide(cid):
        case=svc.decide(identity()[0],cid,body());return jsonify(id=case.id,state=case.state,version=case.version),202

    @app.get(PREFIX+'/abuse/appeals')
    def appeals():
        actor,_=identity()
        rows=db.session.scalars(select(Case).where(Case.snapshot['owner_id'].as_integer()==actor).order_by(Case.created.desc()).limit(20)).all()
        return jsonify(cases=[{'id':c.id,'state':c.state,'version':c.version} for c in rows])

    @app.post(PREFIX+'/moderation/cases/<cid>/appeals')
    def appeal(cid):
        data=body();require(set(data)=={'version','reason'},'BAD_REQUEST',400)
        case=svc.appeal(identity()[0],cid,data['version'],data['reason']);return jsonify(id=case.id,state=case.state,version=case.version),202

    @app.get(PREFIX+'/abuse/ui')
    def ui():
        actor,_=identity();return render_template('report.html',csrf=session['csrf'],key='ui-'+__import__('secrets').token_hex(16),prefix=PREFIX)

    @app.get(PREFIX+'/abuse/ui/reports/<rid>')
    def ui_report(rid):return render_template('status.html',report=svc.report_view(identity()[0],rid))

    @app.get(PREFIX+'/abuse/ui/cases/<cid>')
    def ui_case(cid):return render_template('case.html',case=svc.case_view(identity()[0],cid),csrf=session['csrf'],expires=svc.clock()+3600,prefix=PREFIX)

    @app.post(PREFIX+'/abuse/ui/report')
    def ui_submit():
        actor,_=identity();description=request.form.get('description','');number=request.form.get('repository_id','')
        require(number.isascii() and number.isdigit(),'BAD_REQUEST',400)
        row,_=svc.submit(actor,request.form.get('key'),{'repository_id':int(number),'category':request.form.get('category'),
             'description':description,'evidence_digest':sha(description.encode())})
        return redirect(url_for('ui_report',rid=row.id),code=303)

    @app.post(PREFIX+'/abuse/ui/cases/<cid>')
    def ui_decide(cid):
        actor,_=identity();version=request.form.get('version','');require(version.isascii() and version.isdigit(),'BAD_REQUEST',400)
        if request.form.get('command')=='triage':svc.triage(actor,cid,int(version),request.form.get('classification'))
        else:
            expires=request.form.get('expires','');require(expires.isascii() and expires.isdigit(),'BAD_REQUEST',400)
            svc.decide(actor,cid,{'version':int(version),'phase':request.form.get('phase'),'action':request.form.get('action'),
                'reason':request.form.get('reason'),'evidence_digest':request.form.get('evidence_digest'),'expires':int(expires)})
        return redirect(url_for('ui_case',cid=cid),code=303)

    @app.get(PREFIX+'/abuse/ui/appeals')
    def ui_appeals():
        actor,_=identity()
        rows=db.session.scalars(select(Case).where(Case.snapshot['owner_id'].as_integer()==actor).order_by(Case.created.desc()).limit(20)).all()
        return render_template('appeals.html',cases=rows,csrf=session['csrf'],prefix=PREFIX)

    @app.post(PREFIX+'/abuse/ui/appeals/<cid>')
    def ui_appeal(cid):
        version=request.form.get('version','');require(version.isascii() and version.isdigit(),'BAD_REQUEST',400)
        svc.appeal(identity()[0],cid,int(version),request.form.get('reason',''))
        return redirect(url_for('ui_appeals'),code=303)

    @app.cli.command('purge-c09')
    def purge():print(svc.purge())

    @app.cli.command('init-c09-db')
    def initialize():
        require(app.test_cli_runner().invoke(args=['init-c04-db']).exit_code==0,'MIGRATION_FAILED',503)
        for raw in ['0',*svc.policy['repositories']]:
            repo=int(raw)
            if db.session.get(Target,repo) is None:db.session.add(Target(repository_id=repo))
        db.session.commit();print('C09 additive schema ready')

    return app
