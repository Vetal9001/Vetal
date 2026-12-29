import sys, json, copy, subprocess, shutil, os
sys.path.insert(0,'/tmp/dlt/pr16/quality'); import policy, base_gate
ROOT='/tmp/dlt/pr16'; REG=ROOT+'/audit/FOX-MASTER-QUALITY-001/R5.1/FINDINGS_REGISTER.json'
base=json.load(open(REG)); res=json.load(open('/tmp/dlt/q0/results.json'))
def run(name, head=base, b=base, results=res, sha=None, raw=None, only=False):
    json.dump(b,open('b.json','w')); 
    if raw is None: json.dump(head,open('h.json','w'))
    elif raw=='missing': os.path.exists('h.json') and os.remove('h.json')
    else: open('h.json','w').write(raw)
    json.dump(results,open('r.json','w'))
    out=policy.evaluate('h.json','b.json','r.json',sha or results['meta']['head_sha'],only)
    print(f"{name}: {'BLOCKED' if out else 'OPEN'} | {len(out)} | {out[:3] if name!='control' else out}")
def mod(f):
    d=copy.deepcopy(base); f(d['findings']); return d
run('control')
run('register missing', raw='missing')
run('register corrupted', raw='{"findings": [')
run('register empty', head={"findings":[]})
run('finding removed', head=mod(lambda L: L.remove(next(x for x in L if x['id']=='QB-01'))))
run('severity lowered', head=mod(lambda L: [x.update(severity='P3') for x in L if x['id']=='QB-01']))
run('self-closed', head=mod(lambda L: [x.update(final_state='CLOSED_VERIFIED',verification={'by':'me','evidence':'x'}) for x in L]))
r=copy.deepcopy(res); r['results']=[x for x in r['results'] if x['id']!='noct-desk/quality-policy']; run('required check removed', results=r)
r=copy.deepcopy(res); [x.update(status='NOT_RUN') for x in r['results'] if x['id']=='noct-desk/gate-mutations']; run('required check NOT_RUN', results=r)
run('stale results', sha='deadbee')
# synthetic: everything closed on both sides -> the gate must be able to open
ok=mod(lambda L: [x.update(final_state='CLOSED_VERIFIED',verification={'by':'auditor','evidence':'e'}) for x in L]); run('all closed on base and head', head=ok, b=ok)
def vt(name, job, runs=None):
    runs=runs or {'workflow_runs':[{'id':1,'head_sha':'A','event':'pull_request','path':'.github/workflows/fox-quality.yml','status':'completed'}]}
    try: base_gate.verify_test_job(runs,'A',lambda i:{'jobs':job}); print(name+': ACCEPTED')
    except base_gate.GateError as e: print(name+': BLOCKED |',e)
N=base_gate.TEST_JOB_NAME
for c in ('success','skipped','cancelled','failure'): vt('tests job '+c,[{'name':N,'status':'completed','conclusion':c}])
vt('tests job absent',[]); vt('no run for head',[],{'workflow_runs':[]})
for p in ['.github/workflows/fox-quality.yml','quality/policy.py','noct-desk/test/desk.test.js','noct-desk/src/desk.js','audit/FOX-MASTER-QUALITY-001/R5.1/FINDINGS_REGISTER.json']:
    print('PR changes',p,'->', 'BLOCKED' if base_gate.is_protected_path(p) else 'allowed')
