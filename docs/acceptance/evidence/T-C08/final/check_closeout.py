import pathlib,json,tempfile,shutil,importlib.util,copy
r=pathlib.Path(__file__).resolve().parents[5];s=importlib.util.spec_from_file_location('delivery',r/'services/integration/c08/check_delivery.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
h=json.loads((r/'docs/planning/ai-handoffs/T-C08/handoff.json').read_text());m.verify_closeout(h)
with tempfile.TemporaryDirectory(prefix='luojia-c08-closeout-negative-') as t:
 e=pathlib.Path(t);shutil.copytree(m.EVIDENCE/'final',e/'final');m.EVIDENCE=e
 original=(e/'final/closeout.json').read_bytes();n=0
 for key,value in [('result','FAIL'),('production_deployed',True),('security_cases',{})]:
  data=json.loads(original);data[key]=value;(e/'final/closeout.json').write_text(json.dumps(data))
  try:m.verify_closeout(h)
  except AssertionError:n+=1
  else:raise AssertionError('invalid closeout accepted')
 (e/'final/closeout.json').write_bytes(original)
 q=e/'final/confirmed.json';q.write_bytes(q.read_bytes()+b'\n')
 try:m.verify_closeout(h)
 except AssertionError:n+=1
 else:raise AssertionError('changed native report accepted')
print(json.dumps({'result':'PASS','negative_cases_rejected':n,'positive_closeout_verified':True}))
