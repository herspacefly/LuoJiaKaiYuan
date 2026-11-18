"""C08-owned observation of existing fixed C04/B05/D05/D08 controllers.

No upstream files change. No synthetic PR, base, candidate or producer is created
for the real upstream job; missing C08 assignments remain explicitly unassigned.
"""
import copy,json,os,stat,traceback
from pathlib import Path
from c03.app import db
from c04.controller import RuntimeProof as OriginalProof
from c04.ledger import Task,Report,BoundaryError
from c08.app import create_app
from c08.models import Evidence,Permit
from c08.c04_observer import collect_unassigned


def empty_policy():
    return {'instance_id':'c08-native-observation','repositories':{},'profiles':{kind:{'producer':'unconfigured-'+kind,'config_digest':'0'*64,'tool_digest':'0'*64,'rules_digest':'0'*64,'workflow_digest':'0'*64,'max_age':86400} for kind in ['secret','sast','sca','ci']},'intelligence':{'vulnerability':'0'*64,'malicious_package':'0'*64},'report_max_age':86400,'permit_seconds':60}

class Recorder:
    def __init__(self,sink=None):self.apps=[];self.proofs={};self.records=[];self.sink=sink
    def proof(self,ledger,task_id,lease):
        value=OriginalProof(ledger,task_id,lease);self.proofs[task_id]=value;return value
    def app(self,config):
        app=create_app(dict(config,C08_POLICY=empty_policy()));self.apps.append(app);ledger=app.extensions['c04'];original=ledger.result
        def observed(fingerprint,task_id,lease,report):
            stored,duplicate=original(fingerprint,task_id,lease,report)
            if not duplicate:self.capture(app,task_id,stored.id)
            return stored,duplicate
        ledger.result=observed;return app
    def capture(self,app,task_id,report_id):
        task=db.session.get(Task,task_id);report=db.session.get(Report,report_id)
        record={'task_id':task_id,'report_id':report_id,'native_kind':task.kind,'native_binding':copy.deepcopy(task.binding),'runtime':copy.deepcopy(task.runtime),
            'execution':report.content['execution'],'cleanup':report.content['cleanup'],'coverage':report.content['coverage'],'verdict':report.content['verdict'],'native_report_digest':report.digest}
        try:
            assert not app.testing
            try:
                observation=collect_unassigned(app.extensions['c08'],report_id,self.proofs.get(task_id));record['collection']='STORED_NOT_ELIGIBLE';record['reason']=observation.reason
                assert report.content['cleanup']=='confirmed' and observation.candidate is None and observation.binding==task.binding
            except BoundaryError as exc:
                db.session.rollback();record['collection']='REJECTED';record['reason']=exc.code
                if report.content['cleanup']=='confirmed':raise
            assert db.session.query(Evidence).count()==0 and db.session.query(Permit).count()==0
            record['gate_eligible']=False;record['result']='PASS';db.session.commit()
        except Exception as exc:
            db.session.rollback();record['result']='FAIL';record['error_type']=type(exc).__name__;record['error_code']=getattr(exc,'code',None)
            record['error_trace']=[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(exc.__traceback__)]
        self.records.append(record)
        if self.sink:
            fd=os.open(self.sink,os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'w') as stream:
                info=os.fstat(stream.fileno());assert stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_mode&0o077==0
                os.ftruncate(stream.fileno(),0);json.dump(self.records,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
