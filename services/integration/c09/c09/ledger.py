"""C04 admission decorator, sharing the durable target lock with moderation.

All current C04 enqueue/claim/result paths resolve bindings. Holding this lock
through their transaction prevents a new claim crossing restriction admission.
Read-only C04 report routes still revalidate Gitea's native repository ACL.
"""
from sqlalchemy import select
from c03.app import db
from c04.ledger import Ledger,require
from .service import Target,Case

class ModeratedLedger(Ledger):
    def resolve(self,repo,grant_id=None,requested=None):
        target=db.session.scalar(select(Target).where(Target.repository_id==repo).with_for_update().execution_options(populate_existing=True))
        if str(repo) in self.app.extensions['c09'].policy['repositories']:
            require(target is not None,'MIGRATION_REQUIRED',503)
        if target is not None and target.case_id:
            case=db.session.get(Case,target.case_id,populate_existing=True)
            require(case is not None and case.state not in ['restricting','restricted','appeal_review','restore_authorized','restoring'],'NOT_FOUND',404)
        return super().resolve(repo,grant_id,requested)
