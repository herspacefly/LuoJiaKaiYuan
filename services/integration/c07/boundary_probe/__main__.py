import argparse
import json
from pathlib import Path
import sys
from .protocol import ProbeError, require, read_json, coverage
from .runtime import ROOT, preflight, prepared_objects, run_receive, run_status_spoof


def main(argv=None):
    parser=argparse.ArgumentParser(description='C07 isolated test-only boundary probes')
    commands=parser.add_subparsers(dest='command',required=True)
    collect=commands.add_parser('run')
    collect.add_argument('--manifest',required=True)
    collect.add_argument('--case',required=True)
    collect.add_argument('--allow-test-write',action='store_true')
    collect.add_argument('--report',required=True)
    assess=commands.add_parser('coverage')
    assess.add_argument('--observation',action='append',default=[])
    assess.add_argument('--report',required=True)
    args=parser.parse_args(argv)
    result={'result':'BLOCKED','task_id':'T-C07','production_authorization':False}
    code=2
    try:
        catalog=read_json(ROOT/'docs/contracts/c07-experiment/cases.json')
        if args.command=='coverage':
            observations=[]
            for path in args.observation:
                data=read_json(path)
                if data.get('result')=='OBSERVATION_ONLY' and data.get('task_id')=='T-C07':
                    data=data['observation']
                observations.append(data)
            result=coverage(catalog,observations)
        else:
            require(args.allow_test_write,'TEST_WRITE_NOT_AUTHORIZED')
            matches=[c for c in catalog['cases'] if c['id']==args.case]
            require(len(matches)==1,'UNKNOWN_CASE')
            case=matches[0];manifest=read_json(args.manifest)
            source=preflight(manifest)
            # Gate before any subprocess, network, temp object copy or write.
            with prepared_objects(manifest,source) as isolated:
                if case['scenario']=='forged_status':
                    result=run_status_spoof(manifest,case,isolated)
                else:result=run_receive(manifest,case,isolated)
            result={'result':'OBSERVATION_ONLY','task_id':'T-C07','production_authorization':False,
                    'observation':result}
            code=0
    except ProbeError as exc:result['code']=str(exc)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):result['code']='INVALID_INPUT_OR_ENVIRONMENT'
    try:Path(args.report).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    except OSError:
        print('REPORT_WRITE_FAILED',file=sys.stderr);return 2
    print(result['result'])
    return code


if __name__=='__main__':sys.exit(main())
