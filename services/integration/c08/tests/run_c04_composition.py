"""Unchanged C04 regression suite composed with C08; no real platform calls."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'c04/tests'))
import test_ledger
from c08.app import create_app
from test_gate import Fixture

def composed(config):
    # Reuse only the policy's structural fixture, never run its setup/DB methods.
    profiles={k:{'producer':'synthetic-'+k,'config_digest':'a'*64,'tool_digest':'b'*64,'rules_digest':'c'*64,'workflow_digest':'d'*64,'max_age':3600} for k in ['secret','sast','sca','ci']}
    policy={'instance_id':'regression','repositories':{},'profiles':profiles,'intelligence':{'vulnerability':'e'*64,'malicious_package':'f'*64},'report_max_age':3600,'permit_seconds':60}
    return create_app(dict(config,C08_POLICY=policy))

test_ledger.create_app=composed
if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parents[2]/'c04/tests')))
    sys.exit(not result.wasSuccessful())
