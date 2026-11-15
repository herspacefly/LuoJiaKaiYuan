"""Trusted in-process B04 controller observation; NEVER exposed as an HTTP route.

Instantiate only alongside an admitted B04/B05/D08 controller. The job has no
reference to this object, integration DB, socket, or controller certificate.
"""
import copy
import re
from .ledger import require, sha


class RuntimeProof:
    def __init__(self, ledger, task_id, lease):
        self.ledger,self.task_id,self.lease=ledger,task_id,copy.deepcopy(lease)
        self.receipt=None;self.observed=None;self.cleanup=None;self.cleanup_failed=False

    def bind(self, controller, record, inspected):
        # The caller first invokes the controller's original _ready/_ready_scan.
        # Re-read from the dedicated daemon; never use a job-provided inspect JSON.
        actual=controller._inspect(record['name'])
        require(actual==inspected,'BINDING_MISMATCH',409)
        require(controller._owned(actual)=={k:record[k] for k in ('environment_id','job_id','name')},'BINDING_MISMATCH',409)
        require(type(actual.get('Id')) is str and re.fullmatch('[0-9a-f]{64}',actual['Id']),'BINDING_MISMATCH',409)
        hc=actual['HostConfig'];cfg=actual['Config']
        require(hc['ReadonlyRootfs'] is True and hc['Privileged'] is False and hc['NetworkMode']=='none'
                and not hc.get('Binds') and cfg['User']=='65532:65532','BINDING_MISMATCH',409)
        from c03.app import db
        from .ledger import Task
        task=db.session.get(Task,self.task_id);require(task is not None,'NOT_FOUND',404)
        receipt={k:task.plan[k] for k in ('config_digest','tool_digest','rules_digest','workflow_digest')}
        receipt.update(job_id=record['job_id'],container_id=actual['Id'],binding_digest=sha(task.binding))
        self.ledger.current_binding(task)
        self.ledger.attach_runtime(self.task_id,self.lease,receipt)
        self.controller=controller
        self.receipt=copy.deepcopy(receipt)
        self.observed={k:record[k] for k in ('environment_id','job_id','name')}
        return actual

    def destroyed(self,controller,record,outcome):
        require(self.observed is not None and self.observed=={k:record[k] for k in self.observed},'BINDING_MISMATCH',409)
        require(outcome.get('status')=='clean' and outcome.get('residue') is False,'CLEANUP_UNCONFIRMED',503)
        # _inventory fails closed if daemon identity/listing/ownership is unknown.
        remaining=controller._inventory()
        for identifier in remaining:
            item=controller._inspect(identifier)
            require(item['Id']!=self.receipt['container_id'] and item['Name']!='/'+record['name'],'CLEANUP_UNCONFIRMED',503)
        if not self.cleanup_failed:self.cleanup={'status':'clean','residue':False}
        return outcome

    def failed_cleanup(self):
        self.cleanup_failed=True;self.cleanup={'status':'failed','residue':None}

    def verify(self,task,receipt):
        require(self.receipt is not None and receipt==self.receipt==task.runtime and self.task_id==task.id,'BINDING_MISMATCH',409)
        require(self.cleanup is not None,'CLEANUP_UNCONFIRMED',503)
        return self.cleanup
