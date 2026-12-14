"""Allocation-only checks: no torch import or local training."""
import ast,json,numpy as np,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];p=root/'Saved/MimicKitSlowLoco/package/pipeline';sys.path.insert(0,str(p))
from disabled_limb_rules import valid_codes
ns={'np':np};tree=ast.parse((p/'adaptive_slow_rows.py').read_text());nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ['retention_distribution','quota_counts']];exec(compile(ast.Module(nodes,type_ignores=[]),'sampling','exec'),ns)
labels=['crawl','crawl_idle','agonising','agonising_idle','limpL','limpR','lying','sitting','limpL_idle','limpR_idle'];tasks=[]
for m,name in enumerate(labels):
 for k in range(4):
  codes=([8 if name.startswith('limpL') else 4 if name.startswith('limpR') else 0] if k==0 else valid_codes(name,k))
  if name in ['lying','sitting'] and k:codes=[]
  for c in codes:tasks.append((m,k,c))
tasks=np.array(tasks);n=len(tasks);f=np.zeros(n);u=np.ones(n);q=np.full(n,.1)
plan=ns['retention_distribution'];quota=ns['quota_counts'];base,floor,_=plan(tasks,f,u,q,f,q)
failing=(tasks[:,0]==4)&(tasks[:,1]==3);f[failing]=1;u[failing]=.1
hard,_,_=plan(tasks,f,u,q,np.zeros(n),q)
assert hard[failing].sum()>base[failing].sum()
assert hard[(tasks[:,0]==4)&(tasks[:,1]==0)].sum()>=.02
f[:]=.4;best=f.copy();best[failing]=0.;u[:]=.6
reg,_,_=plan(tasks,f,u,q,best,q);steady,_,_=plan(tasks,f,u,q,f,q)
assert reg[failing].sum()>steady[failing].sum()
rng=np.random.default_rng(67)
for _ in range(1000):
 f=rng.random(n);u=rng.random(n);q=rng.random(n);probs,floor,_=plan(tasks,f,u,q,f*rng.random(n),q*rng.random(n));counts=quota(probs,floor,2048)
 assert counts.sum()==2048 and (counts>=np.ceil(floor*2048)).all()
 for m,k in set(map(tuple,tasks[:,:2])):assert probs[(tasks[:,0]==m)&(tasks[:,1]==k)].sum()<=.15000001
out=dict(passed=True,fuzz_cases=1000,tasks=n,groups=len(set(map(tuple,tasks[:,:2]))),retention_floors=True,hard_tasks_prioritized=True,regression_boost=True)
(root/'Saved/MimicKitSlowLoco/retention-sampling-20261109/local-allocation-tests.json').write_text(json.dumps(out));print(out)
for f in ['adaptive_slow_rows.py','slow_loco_disabled.py','train.py']:compile((p/f).read_text(),f,'exec')
