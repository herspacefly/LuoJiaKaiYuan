"""Run unchanged C04 regression suite against the C09 application composition."""
from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'c04/tests'))
import test_ledger
from c09.app import create_app

def composed(config):
    return create_app(dict(config,C09_POLICY={'repositories':{},'staff':{}},C09_EXECUTION_LOCK=config['C03_SESSION_DIR']+'-controller.lock'))

test_ledger.create_app=composed
if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parents[2]/'c04/tests')))
    sys.exit(not result.wasSuccessful())
