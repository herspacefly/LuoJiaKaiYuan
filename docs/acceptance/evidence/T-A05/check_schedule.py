"""仅检查排期草案；不访问网络，不将草案可读误报为最终签署通过。
从仓库根 python3 docs/acceptance/evidence/T-A05/check_schedule.py
退出0：草案与拒绝反例正确；退出1：结构/事实/门禁校验失败。
"""
import copy
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker, ValidationError
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
def gate(plan):
    for r in plan['roles']:
        if r['available_person_days'] is None or r['unavailable_dates'] is None or not r['review_slots'] or r['onboarding_result']!='PASS' or not r['confirmation_record']:
            return 'BLOCKED'
        if r['available_person_days'] < r['remaining_p0_person_days']:
            return 'BLOCKED'
    if not plan['target_confirmed'] or plan['additional_review_rework_person_days'] is None:
        return 'BLOCKED'
    if not all(x['result']=='PASS' and x['reviewer'] and x['record'] for x in plan['reviews']):
        return 'BLOCKED'
    sig=plan['signature']
    if sig['result']!='PASS' or not all(sig[k] for k in ['signer','source_commit','record']):
        return 'BLOCKED'
    return 'PASS'
def validate(plan):
    Draft202012Validator(json.loads((HERE/'schedule.schema.json').read_text()),format_checker=FormatChecker()).validate(plan)
    assert {r['role'] for r in plan['roles']}==set('ABCD'), 'duplicate/missing role'
    assert sum(r['remaining_p0_person_days'] for r in plan['roles'])==38, 'remaining estimate drift'
    assert [(r['role'],r['github']) for r in plan['roles']]==[('A','herspacefly'),('B','qwqwq397'),('C','PYbCu'),('D','JJLR7')], 'identity drift'
    assert plan['buffer']==dict(task='T-A09',duration_days=2,participants=['A','B','C','D'],included_in_38=False), 'buffer drift'
    assert plan['gate']==gate(plan), 'false final gate'
    if plan['gate']=='PASS':
        for r in plan['roles']:
            assert (ROOT/r['confirmation_record']).is_file(), 'missing confirmation evidence'
        for x in [*plan['reviews'],plan['signature']]:
            assert (ROOT/x['record']).is_file(), 'missing review/signature evidence'
def main():
    plan=json.loads((HERE/'schedule.example.json').read_text());validate(plan)
    rejected=[]
    mutations={
      'missing capacities marked PASS':lambda p:p.update(gate='PASS'),
      'unknown capacity converted to zero':lambda p:p['roles'][0].update(available_person_days=-1),
      'duplicate role':lambda p:p['roles'][1].update(role='A'),
      'invented identity':lambda p:p['roles'][0].update(github='unconfirmed'),
      'missing P0 estimate':lambda p:p.update(remaining_p0_person_days=0),
      'buffer removed':lambda p:p['buffer'].update(duration_days=0),
      'unconfirmed date accepted':lambda p:p.update(gate='PASS',target_confirmed=True),
      'missing review accepted':lambda p:p.update(gate='PASS',additional_review_rework_person_days=0),
    }
    for name,mutate in mutations.items():
        bad=copy.deepcopy(plan);mutate(bad)
        try:validate(bad)
        except (AssertionError, ValidationError):
            rejected.append(name)
        else:raise AssertionError('negative accepted: '+name)
    print(json.dumps(dict(result='PASS',scope='draft_structure_and_fail_closed_gate',final_gate=gate(plan),remaining_p0_person_days=38,rejected_negative_cases=rejected,manual_results='NOT_RUN'),ensure_ascii=False,indent=2))
if __name__=='__main__': main()
