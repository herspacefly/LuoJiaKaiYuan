"""Reuse only trustworthy in-process fixture builders, not old test results."""
import importlib.util,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
def fixture(task,filename):
    name='c06_fixture_'+task+'_'+filename.replace('.','_')
    if name not in sys.modules:
        path=ROOT/'services/integration'/task/'tests'/filename
        spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return sys.modules[name].Fixture
