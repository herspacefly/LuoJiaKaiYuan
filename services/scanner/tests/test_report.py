"""Report data validation; authenticated ledger/cleanup are explicit doubles."""
import copy
from datetime import datetime, timedelta
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from luojia_scanner.objects import digest
from luojia_scanner.report import usable
from luojia_scanner.service import scan
from test_adapter import Objects, ToolDouble


class ReportTests(unittest.TestCase):
    def setUp(self):
        objects=Objects()
        head=objects.commit({'safe.txt':('100644',objects.blob('safe'))})
        self.report=scan(objects.snapshot({'refs/heads/main':head}),[],'initial',ToolDouble())
        self.context={'binding_digest':self.report['binding_digest'],
                      'profile_digest':self.report['profile_digest'],
                      'covered_objects':self.report['covered_objects'],
                      'producer_verified':True,'cleanup_verified':True,
                      'now':datetime.fromisoformat(self.report['created_at'])}

    def test_default_and_explicit_untrusted_or_unclean_never_usable(self):
        values={k:v for k,v in self.context.items() if k not in ('producer_verified','cleanup_verified')}
        self.assertFalse(usable(self.report,**values))
        for field in ('producer_verified','cleanup_verified'):
            self.assertFalse(usable(self.report,**dict(self.context,**{field:False})))

    def test_complete_bound_fresh_result_with_external_checks(self):
        self.assertTrue(usable(self.report,**self.context))

    def test_missing_failed_partial_stale_wrong_profile_binding_or_coverage(self):
        self.assertFalse(usable({},**self.context))
        self.assertFalse(usable(None,**self.context))
        for field,value in [('status','failed'),('coverage','partial'),('verdict','unknown'),
                            ('profile_digest','f'*64),('binding_digest','f'*64),
                            ('covered_objects',[]),('error_code','TIMEOUT'),('findings',[{}])]:
            with self.subTest(field=field):
                report=copy.deepcopy(self.report);report[field]=value
                report['result_digest']=digest({k:v for k,v in report.items() if k!='result_digest'})
                self.assertFalse(usable(report,**self.context))

    def test_missing_assignment_digests_never_match_missing_report_values(self):
        report=dict(self.report,binding_digest=None,profile_digest=None)
        report['result_digest']=digest({k:v for k,v in report.items() if k!='result_digest'})
        self.assertFalse(usable(report,**dict(self.context,binding_digest=None,profile_digest=None)))

    def test_expiry_exact_boundary_future_and_excessive_validity(self):
        start=self.context['now']
        for clock in (start+timedelta(hours=24),start-timedelta(seconds=1)):
            self.assertFalse(usable(self.report,**dict(self.context,now=clock)))
        report=dict(self.report,expires_at=(start+timedelta(hours=25)).isoformat())
        report['result_digest']=digest({k:v for k,v in report.items() if k!='result_digest'})
        self.assertFalse(usable(report,**self.context))

    def test_tamper_and_timezone_unknown_rejected(self):
        report=dict(self.report,created_at='untrusted input')
        self.assertFalse(usable(report,**self.context))
        self.assertFalse(usable(self.report,**dict(self.context,now=datetime(2026,11,14))))


if __name__=='__main__':unittest.main()
